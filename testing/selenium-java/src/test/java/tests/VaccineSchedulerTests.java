package tests;

import com.aventstack.extentreports.MediaEntityBuilder;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import listeners.TestListener;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.bson.Document;
import org.testng.Assert;
import org.testng.annotations.AfterClass;
import org.testng.annotations.AfterMethod;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.Test;
import pages.AdminDashboardPage;
import pages.AdminLoginPage;
import pages.AppointmentPage;
import pages.BookingPage;
import pages.DashboardPage;
import pages.HomePage;
import pages.LoginPage;
import pages.RegisterPage;
import utils.ConfigReader;
import utils.DriverFactory;
import utils.MongoTestHelper;
import utils.ScreenshotUtils;
import utils.TestDataReader;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Automated STQA test suite executing TC_01 through TC_06 against the real Flask + MongoDB app.
 */
public class VaccineSchedulerTests {

    private static final Logger LOGGER = LogManager.getLogger(VaccineSchedulerTests.class);
    private static final DateTimeFormatter SLOT_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");
    private static final ObjectMapper JSON = new ObjectMapper();

    private String baseUrl;
    private MongoTestHelper mongo;
    private String testUserEmail;
    private String testUserPassword;
    private String adminEmail;
    private String adminPassword;
    private boolean createdEphemeralAdmin;

    @BeforeClass
    public void setUpSuiteData() {
        baseUrl = ConfigReader.getBaseUrl();
        String expectedTestDb = ConfigReader.getMongoTestDb();

        verifyServerTargetsIsolatedDatabase(baseUrl, expectedTestDb);

        mongo = new MongoTestHelper();
        mongo.ensureTestHospitalsPresent();
        mongo.clearTestBookings();

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        testUserEmail = ConfigReader.getQaEnv("QA_USER_EMAIL", "qa.patient." + suffix + "@test.local");
        testUserPassword = ConfigReader.getQaEnv("QA_USER_PASSWORD", "QaPass#" + suffix + "!");
        adminEmail = ConfigReader.getQaEnv("QA_ADMIN_EMAIL", "");
        adminPassword = ConfigReader.getQaEnv("QA_ADMIN_PASSWORD", "");

        if (adminEmail.isBlank() || adminPassword.isBlank()) {
            adminEmail = "qa.admin." + suffix + "@test.local";
            adminPassword = "QaAdmin#" + suffix + "!";
            createdEphemeralAdmin = true;
        }
        mongo.ensureTestAdminAccount(adminEmail, adminPassword);

        LOGGER.info("Configured suite against baseUrl={} and isolated DB={}", baseUrl, expectedTestDb);
    }

    private void verifyServerTargetsIsolatedDatabase(String url, String expectedTestDb) {
        try {
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5))
                    .build();
            HttpRequest req = HttpRequest.newBuilder()
                    .uri(URI.create(url + "/api/health"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();
            HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
            if (resp.statusCode() != 200) {
                Assert.fail("Flask health check failed at " + url + "/api/health (HTTP " + resp.statusCode() + ")");
            }
            JsonNode health = JSON.readTree(resp.body());
            String serverDb = health.path("databaseName").asText("");
            if (!expectedTestDb.equals(serverDb)) {
                Assert.fail(String.format(
                        "Database isolation check failed: Flask at %s is connected to '%s', "
                                + "but QA suite expects '%s'. Start Flask with MONGO_DB_NAME=%s.",
                        url, serverDb.isEmpty() ? "<unknown>" : serverDb, expectedTestDb, expectedTestDb
                ));
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            Assert.fail("Unable to reach Flask server at " + url + "/api/health: " + e.getMessage());
        }
    }

    @BeforeMethod
    public void setUpBrowser() {
        DriverFactory.initDriver();
    }

    @AfterMethod(alwaysRun = true)
    public void tearDownBrowser() {
        DriverFactory.quitDriver();
    }

    @AfterClass(alwaysRun = true)
    public void cleanUpSuite() {
        if (mongo != null) {
            mongo.removeAccountByEmail(testUserEmail);
            if (createdEphemeralAdmin) {
                mongo.removeAccountByEmail(adminEmail);
            }
            mongo.close();
        }
    }

    private BookingPage authenticateAndOpenBookingPage() {
        String patientName = TestDataReader.getPatientField("fullName");
        DashboardPage dashboard;
        if (!mongo.accountExists(testUserEmail)) {
            RegisterPage registerPage = new RegisterPage(DriverFactory.getDriver());
            registerPage.open(baseUrl);
            try {
                dashboard = registerPage.registerUser(patientName, testUserEmail, testUserPassword, testUserPassword);
            } catch (IllegalStateException ex) {
                if (ex.getMessage() != null && ex.getMessage().contains("already exists")) {
                    LoginPage loginPage = new LoginPage(DriverFactory.getDriver());
                    loginPage.open(baseUrl);
                    dashboard = loginPage.login(testUserEmail, testUserPassword);
                } else {
                    throw ex;
                }
            }
        } else {
            LoginPage loginPage = new LoginPage(DriverFactory.getDriver());
            loginPage.open(baseUrl);
            dashboard = loginPage.login(testUserEmail, testUserPassword);
        }
        dashboard.waitForLoaded();
        return dashboard.clickBookAppointment();
    }

    private void attachMilestoneScreenshot(String testCaseId, String label) {
        String path = ScreenshotUtils.captureScreenshot(DriverFactory.getDriver(), testCaseId, label);
        if (path != null && TestListener.getCurrentTest() != null) {
            try {
                TestListener.getCurrentTest().info(
                        "Captured milestone screenshot (" + label + ")",
                        MediaEntityBuilder.createScreenCaptureFromPath(path).build()
                );
            } catch (RuntimeException ignored) {
                // Non-fatal
            }
        }
    }

    @Test(priority = 1, description = "TC_01: Verify Application Launch and Landing Page UI")
    public void tc01VerifyApplicationLaunch() {
        HomePage homePage = new HomePage(DriverFactory.getDriver());
        LOGGER.info("Navigating to {}", baseUrl);
        homePage.open(baseUrl);

        Assert.assertTrue(homePage.getPageTitle().contains("Vaccine Scheduler Optimizer"),
                "Unexpected page title: " + homePage.getPageTitle());
        Assert.assertEquals(homePage.getHeroTitleText(), "Welcome to Vaccine Scheduler Optimizer");
        Assert.assertTrue(homePage.isLoginButtonDisplayed(), "Patient Login button should be visible");
        Assert.assertTrue(homePage.isRegisterButtonDisplayed(), "Register button should be visible");
        Assert.assertTrue(homePage.isWorkflowCardDisplayed(), "Allocation pipeline card should be visible");
        Assert.assertTrue(homePage.isPolicySectionDisplayed(), "Priority policy section should be visible");
        Assert.assertFalse(DriverFactory.getDriver().getPageSource().contains("HTTP 500"),
                "Server error page must not appear");

        attachMilestoneScreenshot("TC_01", "Application_Launch");
    }

    @Test(priority = 2, description = "TC_02: Verify Empty Form Submission Validation and No DB Insertion")
    public void tc02VerifyEmptyFormSubmission() {
        long countBefore = mongo.getBookingCount();
        BookingPage bookingPage = authenticateAndOpenBookingPage();

        // Clear pre-filled patient name and leave DOB & city empty
        bookingPage.clearFullName();
        bookingPage.clickSubmitExpectingValidationError();
        String nameValidation = bookingPage.getValidationMessage();
        LOGGER.info("Observed validation message for empty name: {}", nameValidation);
        Assert.assertEquals(nameValidation, "Please enter a valid patient full name.");

        // With full name restored and DOB/city empty
        bookingPage.enterFullName(TestDataReader.getPatientField("fullName"));
        bookingPage.clickSubmitExpectingValidationError();
        String dobValidation = bookingPage.getValidationMessage();
        LOGGER.info("Observed validation message for empty DOB: {}", dobValidation);
        Assert.assertEquals(dobValidation, "Please select a valid date of birth.");

        Assert.assertTrue(bookingPage.getCurrentUrl().contains("/book"),
                "Invalid form submission must remain on /book");
        Assert.assertEquals(mongo.getBookingCount(), countBefore,
                "No booking record should be inserted on invalid submission");

        attachMilestoneScreenshot("TC_02", "Empty_Form_Validation");
    }

    @Test(priority = 3, description = "TC_03: Verify Vaccine Dropdown Options Against Application Mapping")
    public void tc03VerifyVaccineDropdown() {
        BookingPage bookingPage = authenticateAndOpenBookingPage();

        Assert.assertTrue(bookingPage.isVaccineDropdownEnabled(),
                "Vaccine dropdown should be enabled");

        String initialCategory = "infant";
        bookingPage.selectCategory(initialCategory);
        List<String> actualOptions = bookingPage.getVaccineOptions();
        List<String> expectedOptions = TestDataReader.getVaccinesByCategory().get(initialCategory);

        LOGGER.info("Infant vaccine options observed: {}", actualOptions);
        Assert.assertEquals(actualOptions, expectedOptions,
                "Vaccine dropdown options must match application mapping for infant");
        Assert.assertFalse(actualOptions.contains("Sputnik"),
                "Adult/young-only vaccine 'Sputnik' must not appear for infant");

        bookingPage.selectVaccine("BCG");
        Assert.assertEquals(bookingPage.getSelectedVaccine(), "BCG");

        attachMilestoneScreenshot("TC_03", "Vaccine_Dropdown");
    }

    @Test(priority = 4, description = "TC_04: Verify Dynamic Vaccine Dropdown Updates on Category Change")
    public void tc04VerifyCategoryChange() {
        BookingPage bookingPage = authenticateAndOpenBookingPage();
        Map<String, List<String>> expectedMap = TestDataReader.getVaccinesByCategory();
        List<String> categories = TestDataReader.getPriorityCategories();

        // Start on infant and select BCG (exclusive to infant)
        bookingPage.selectCategory("infant");
        bookingPage.selectVaccine("BCG");
        Assert.assertEquals(bookingPage.getSelectedVaccine(), "BCG");

        for (String category : categories) {
            bookingPage.selectCategory(category);
            List<String> actualOptions = bookingPage.getVaccineOptions();
            List<String> expectedOptions = expectedMap.get(category);

            LOGGER.info("Category '{}' -> vaccine options: {}", category, actualOptions);
            Assert.assertEquals(bookingPage.getSelectedCategory(), category);
            Assert.assertEquals(actualOptions, expectedOptions,
                    "Vaccine options must update dynamically for category: " + category);

            if (!"infant".equals(category)) {
                Assert.assertFalse(actualOptions.contains("BCG"),
                        "Stale infant option 'BCG' must not remain under " + category);
                Assert.assertNotEquals(bookingPage.getSelectedVaccine(), "BCG",
                        "Selected vaccine must reset away from stale option");
            }
        }

        attachMilestoneScreenshot("TC_04", "Category_Change");
    }

    @Test(priority = 5, description = "TC_05: Verify Valid Booking Submission and MongoDB Persistence")
    public void tc05VerifyBookingSubmission() {
        mongo.clearTestBookings();
        BookingPage bookingPage = authenticateAndOpenBookingPage();

        String fullName = TestDataReader.getPatientField("fullName");
        String dob = TestDataReader.getPatientField("dob");
        String category = TestDataReader.getPatientField("category");
        String vaccine = TestDataReader.getPatientField("vaccine");
        String city = TestDataReader.getPatientField("city");

        bookingPage.enterFullName(fullName);
        bookingPage.enterDob(dob);
        bookingPage.selectCategory(category);
        bookingPage.selectVaccine(vaccine);
        bookingPage.enterCity(city);

        List<String> availableHospitals = bookingPage.getAvailableHospitalNames();
        LOGGER.info("Available hospitals observed for city '{}': {}", city, availableHospitals);
        Assert.assertFalse(availableHospitals.isEmpty(),
                "Expected at least one available hospital for city " + city);

        long countBefore = mongo.getBookingCount();
        AppointmentPage appointmentPage = bookingPage.submitValidBooking();

        Assert.assertEquals(appointmentPage.getPatientName(), fullName);
        Assert.assertEquals(appointmentPage.getCategory().toLowerCase(), category);
        Assert.assertEquals(appointmentPage.getVaccine(), vaccine);
        Assert.assertEquals(appointmentPage.getCity(), city);
        Assert.assertEquals(appointmentPage.getStatus().toLowerCase(), "scheduled");
        Assert.assertTrue(availableHospitals.contains(appointmentPage.getAssignedHospital()),
                "Assigned hospital must belong to available hospitals in " + city);
        Assert.assertFalse(appointmentPage.getAppointmentDate().isEmpty(), "Appointment date must be displayed");
        Assert.assertFalse(appointmentPage.getAppointmentTime().isEmpty(), "Appointment time must be displayed");

        // Verify isolated MongoDB persistence and no duplicate booking
        Assert.assertEquals(mongo.getBookingCount(), countBefore + 1,
                "Exactly one booking record must be persisted in vaccine_test");
        Document persisted = mongo.findLatestBookingByEmailAndVaccine(testUserEmail, vaccine);
        Assert.assertNotNull(persisted, "Persisted booking document must exist in vaccine_test.users");
        Assert.assertEquals(persisted.getString("suggestedHospital"), appointmentPage.getAssignedHospital());
        Assert.assertEquals(persisted.getString("status"), "scheduled");

        attachMilestoneScreenshot("TC_05", "Booking_Confirmation");
    }

    @Test(priority = 6, description = "TC_06: Verify DSA Priority Queue Scheduling, Capacity, and Persistence")
    public void tc06VerifyAppointmentSchedule() {
        // Prepare isolated pending batch in Nerul in reverse-priority arrival order (young -> elder -> senior -> infant)
        mongo.clearTestBookings();
        List<Map<String, String>> batch = TestDataReader.getPriorityBatchUsers();
        for (Map<String, String> u : batch) {
            mongo.insertPendingBooking(
                    u.get("fullName"),
                    u.get("dob"),
                    u.get("category"),
                    u.get("vaccine"),
                    u.get("city")
            );
        }
        Assert.assertEquals(mongo.getBookingCount(), 4,
                "All 4 pending batch bookings must exist in vaccine_test.users before opening Admin Console");

        AdminLoginPage adminLoginPage = new AdminLoginPage(DriverFactory.getDriver());
        adminLoginPage.open(baseUrl);
        AdminDashboardPage adminDashboard = adminLoginPage.loginAsAdmin(adminEmail, adminPassword);

        Assert.assertTrue(adminDashboard.getUsersTableText().contains("QA Infant Applicant"),
                "Pending batch bookings must appear in Admin Appointments table");

        adminDashboard.clickSuggestHospitals();
        String statusText = adminDashboard.getScheduleStatusMessage();
        LOGGER.info("Admin scheduling status: {}", statusText);
        Assert.assertTrue(statusText.contains("4 newly scheduled"),
                "Expected all 4 pending bookings to be scheduled. Actual: " + statusText);

        String suggestionsLog = adminDashboard.getSuggestionsLogText();
        Assert.assertTrue(suggestionsLog.contains("QA Infant Applicant"),
                "Suggestions log must contain scheduled infant applicant");
        Assert.assertTrue(adminDashboard.getScheduledStatCount() >= 4,
                "Scheduled KPI metric must reflect scheduled batch");

        // Verify DSA priority order, operating hours, non-conflicting slots, and capacity in MongoDB
        List<Document> nerulBookings = mongo.findBookingsByCity("Nerul");
        Assert.assertEquals(nerulBookings.size(), 4);

        Map<String, Set<String>> hospitalSlots = new HashMap<>();
        Map<String, Map<String, Integer>> hospitalCategoryUsage = new HashMap<>();

        for (Document doc : nerulBookings) {
            String cat = doc.getString("category");
            String hospital = doc.getString("suggestedHospital");
            String scheduledTime = doc.getString("scheduledTime");

            Assert.assertEquals(doc.getString("status"), "scheduled");
            Assert.assertNotNull(hospital);
            Assert.assertNotEquals(hospital, "No hospital in your city");
            Assert.assertNotEquals(hospital, "No slot available in your city");

            LocalDateTime slotDt = LocalDateTime.parse(scheduledTime, SLOT_FMT);
            Assert.assertTrue(slotDt.getHour() >= 9 && slotDt.getHour() < 17,
                    "Assigned slot must fall within 09:00-17:00 operating hours: " + scheduledTime);

            Set<String> usedSlots = hospitalSlots.computeIfAbsent(hospital, k -> new HashSet<>());
            Assert.assertTrue(usedSlots.add(scheduledTime),
                    "Duplicate conflicting slot detected at " + hospital + ": " + scheduledTime);

            Map<String, Integer> catCounts = hospitalCategoryUsage.computeIfAbsent(hospital, k -> new HashMap<>());
            int updatedCount = catCounts.getOrDefault(cat, 0) + 1;
            catCounts.put(cat, updatedCount);
            Assert.assertTrue(updatedCount <= TestDataReader.getHospitalLimit(cat),
                    "Hospital capacity exceeded for category " + cat);
        }

        // Verify strict priority ordering (suggestions log prints in heap extraction order: infant -> senior -> elder -> young)
        int infantIdx = suggestionsLog.indexOf("QA Infant Applicant");
        int seniorIdx = suggestionsLog.indexOf("QA Senior Applicant");
        int elderIdx = suggestionsLog.indexOf("QA Elder Applicant");
        int youngIdx = suggestionsLog.indexOf("QA Young Applicant");
        Assert.assertTrue(infantIdx >= 0 && infantIdx < seniorIdx
                        && seniorIdx < elderIdx && elderIdx < youngIdx,
                "Min-Heap processing order must strictly follow infant -> senior -> elder -> young");

        attachMilestoneScreenshot("TC_06", "Admin_Scheduled_Output");
        adminDashboard.logout();
    }
}
