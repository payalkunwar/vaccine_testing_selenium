package utils;

import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

/**
 * Centralized configuration reader supporting System Properties,
 * Environment Variables, and config.properties defaults.
 */
public final class ConfigReader {

    private static final Properties PROPS = new Properties();

    static {
        String path = "src/test/resources/config.properties";
        try (InputStream in = new FileInputStream(path)) {
            PROPS.load(in);
        } catch (IOException e) {
            try (InputStream cp = ConfigReader.class.getClassLoader().getResourceAsStream("config.properties")) {
                if (cp != null) {
                    PROPS.load(cp);
                }
            } catch (IOException ignored) {
                // Fall back to env/defaults
            }
        }
    }

    private ConfigReader() {
    }

    public static String get(String key, String defaultValue) {
        String sys = System.getProperty(key);
        if (sys != null && !sys.isBlank()) {
            return sys.trim();
        }
        String envKey = key.toUpperCase().replace('.', '_');
        String env = System.getenv(envKey);
        if (env != null && !env.isBlank()) {
            return env.trim();
        }
        String prop = PROPS.getProperty(key);
        return (prop != null && !prop.isBlank()) ? prop.trim() : defaultValue;
    }

    public static String getBaseUrl() {
        return get("base.url", "http://127.0.0.1:5000");
    }

    public static String getBrowser() {
        return get("browser", "chrome");
    }

    public static boolean isHeadless() {
        return Boolean.parseBoolean(get("headless", "true"));
    }

    public static int getExplicitWaitSeconds() {
        return Integer.parseInt(get("explicit.wait.seconds", "12"));
    }

    public static long getSlowMoDelayMs() {
        String raw = get("slowmo.delay.ms", "1000");
        try {
            return Math.max(0L, Long.parseLong(raw));
        } catch (NumberFormatException e) {
            return 1000L;
        }
    }

    public static String getMongoUri() {
        return get("mongo.uri", "mongodb://localhost:27017/");
    }

    public static String getMongoTestDb() {
        String dbName = get("mongo.test.db", "vaccine_test");
        if ("vaccine".equalsIgnoreCase(dbName)) {
            throw new IllegalStateException(
                    "Refusing to run QA automation against production 'vaccine' database. Use 'vaccine_test'."
            );
        }
        return dbName;
    }

    public static String getMongoSourceDb() {
        return get("mongo.source.db", "vaccine");
    }

    public static String getReportsDir() {
        return get("reports.dir", "../reports");
    }

    public static String getScreenshotsDir() {
        return get("screenshots.dir", "../screenshots");
    }

    public static String getTestDataPath() {
        return get("testdata.path", "src/test/resources/testdata.json");
    }

    public static String getQaEnv(String envName, String fallback) {
        String val = System.getProperty(envName);
        if (val != null && !val.isBlank()) {
            return val.trim();
        }
        val = System.getenv(envName);
        return (val != null && !val.isBlank()) ? val.trim() : fallback;
    }
}
