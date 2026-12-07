package utils;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.bson.Document;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.security.spec.InvalidKeySpecException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;

/**
 * Isolated MongoDB helper strictly scoped to the `vaccine_test` database.
 * Never modifies or drops the production `vaccine` database.
 */
public class MongoTestHelper implements AutoCloseable {

    private static final Logger LOGGER = LogManager.getLogger(MongoTestHelper.class);
    private static final String SALT_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    private static final SecureRandom RANDOM = new SecureRandom();

    private final MongoClient client;
    private final MongoDatabase testDb;
    private final MongoDatabase sourceDb;

    public MongoTestHelper() {
        String testDbName = ConfigReader.getMongoTestDb();
        String sourceDbName = ConfigReader.getMongoSourceDb();
        if ("vaccine".equalsIgnoreCase(testDbName)) {
            throw new IllegalStateException("Test database must never be 'vaccine'.");
        }
        this.client = MongoClients.create(ConfigReader.getMongoUri());
        this.testDb = client.getDatabase(testDbName);
        this.sourceDb = client.getDatabase(sourceDbName);
        LOGGER.info("Connected MongoTestHelper to isolated test DB '{}'", testDbName);
    }

    /**
     * Copies hospital records read-only from `vaccine.schedule` into `vaccine_test.schedule`
     * if `vaccine_test.schedule` is empty, or ensures known hospitals exist.
     */
    public void ensureTestHospitalsPresent() {
        MongoCollection<Document> testHospitals = testDb.getCollection("schedule");
        if (testHospitals.countDocuments() > 0) {
            return;
        }
        List<Document> sourceDocs = sourceDb.getCollection("schedule").find().into(new ArrayList<>());
        if (!sourceDocs.isEmpty()) {
            List<Document> copies = new ArrayList<>();
            for (Document doc : sourceDocs) {
                Document copy = new Document(doc);
                copy.remove("_id");
                copies.add(copy);
            }
            testHospitals.insertMany(copies);
            LOGGER.info("Copied {} read-only hospital records into test DB.", copies.size());
        } else {
            List<Document> fallback = List.of(
                    new Document("Hospital Name", "Cloudnine Hospital")
                            .append("Address", "Sector 21, Vashi, Navi Mumbai – 400703")
                            .append("Ownership Type", "Private"),
                    new Document("Hospital Name", "Adhaar Orthopedic Hospital")
                            .append("Address", "Nerul, Navi Mumbai – 400706")
                            .append("Ownership Type", "Private")
            );
            testHospitals.insertMany(fallback);
            LOGGER.info("Seeded {} test hospital records into test DB.", fallback.size());
        }
    }

    public void clearTestBookings() {
        testDb.getCollection("users").deleteMany(new Document());
        LOGGER.info("Cleared bookings in isolated test DB '{}'.", testDb.getName());
    }

    public long getBookingCount() {
        return testDb.getCollection("users").countDocuments();
    }

    public Document findLatestBookingByEmailAndVaccine(String email, String vaccine) {
        return testDb.getCollection("users")
                .find(Filters.and(Filters.eq("email", email.toLowerCase()), Filters.eq("vaccine", vaccine)))
                .sort(new Document("createdAt", -1))
                .first();
    }

    public List<Document> findBookingsByCity(String city) {
        return testDb.getCollection("users")
                .find(Filters.eq("city", city))
                .into(new ArrayList<>());
    }

    public void insertPendingBooking(String fullName, String dob, String category, String vaccine, String city) {
        Document doc = new Document("bookingId", UUID.randomUUID().toString())
                .append("fullName", fullName)
                .append("dob", dob)
                .append("category", category)
                .append("vaccine", vaccine)
                .append("city", city)
                .append("suggestedHospital", "Not Assigned Yet")
                .append("scheduledTime", "-")
                .append("slotReason", "Awaiting priority queue scheduling.")
                .append("status", "pending");
        testDb.getCollection("users").insertOne(doc);
    }

    public boolean accountExists(String email) {
        return testDb.getCollection("accounts").countDocuments(Filters.eq("email", email.toLowerCase())) > 0;
    }

    /**
     * Ensures an isolated admin account exists inside `vaccine_test.accounts` using
     * Werkzeug-compatible PBKDF2-SHA256 hashing so TC_06 never relies on hardcoded secrets.
     */
    public void ensureTestAdminAccount(String email, String plainPassword) {
        String normalized = email.trim().toLowerCase();
        if (accountExists(normalized)) {
            return;
        }
        String now = Instant.now().toString();
        Document adminDoc = new Document("userId", UUID.randomUUID().toString())
                .append("fullName", "QA Operations Admin")
                .append("email", normalized)
                .append("passwordHash", generateWerkzeugPbkdf2Hash(plainPassword))
                .append("role", "admin")
                .append("createdAt", now)
                .append("updatedAt", now);
        testDb.getCollection("accounts").insertOne(adminDoc);
        LOGGER.info("Created isolated QA admin account in '{}'.", testDb.getName());
    }

    public void removeAccountByEmail(String email) {
        testDb.getCollection("accounts").deleteMany(Filters.eq("email", email.toLowerCase()));
    }

    private String generateWerkzeugPbkdf2Hash(String password) {
        int iterations = 600000;
        StringBuilder salt = new StringBuilder(16);
        for (int i = 0; i < 16; i++) {
            salt.append(SALT_CHARS.charAt(RANDOM.nextInt(SALT_CHARS.length())));
        }
        try {
            PBEKeySpec spec = new PBEKeySpec(
                    password.toCharArray(),
                    salt.toString().getBytes(StandardCharsets.UTF_8),
                    iterations,
                    256
            );
            SecretKeyFactory skf = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            byte[] hash = skf.generateSecret(spec).getEncoded();
            return "pbkdf2:sha256:" + iterations + "$" + salt + "$" + HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException | InvalidKeySpecException e) {
            throw new IllegalStateException("Failed to hash QA admin password", e);
        }
    }

    @Override
    public void close() {
        client.close();
    }
}
