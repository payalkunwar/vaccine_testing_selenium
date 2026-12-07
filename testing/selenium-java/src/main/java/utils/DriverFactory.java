package utils;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.firefox.FirefoxDriver;
import org.openqa.selenium.firefox.FirefoxOptions;

import java.io.File;
import java.time.Duration;

/**
 * Manages thread-safe Selenium WebDriver lifecycle using Selenium Manager.
 */
public final class DriverFactory {

    private static final Logger LOGGER = LogManager.getLogger(DriverFactory.class);
    private static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();

    private DriverFactory() {
    }

    public static void initDriver() {
        String browser = ConfigReader.getBrowser().toLowerCase();
        boolean headless = ConfigReader.isHeadless();
        LOGGER.info("Initializing {} WebDriver (headless={})", browser, headless);

        WebDriver webDriver;
        if ("firefox".equals(browser)) {
            FirefoxOptions ffOptions = new FirefoxOptions();
            if (headless) {
                ffOptions.addArguments("-headless");
            }
            webDriver = new FirefoxDriver(ffOptions);
        } else {
            ChromeOptions options = new ChromeOptions();
            if (headless) {
                options.addArguments("--headless=new");
            }
            options.addArguments("--no-sandbox");
            options.addArguments("--disable-dev-shm-usage");
            options.addArguments("--window-size=1440,900");

            String macChrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
            if (new File(macChrome).exists()) {
                options.setBinary(macChrome);
            }
            webDriver = new ChromeDriver(options);
        }

        webDriver.manage().timeouts().implicitlyWait(Duration.ofSeconds(0));
        webDriver.manage().timeouts().pageLoadTimeout(Duration.ofSeconds(30));
        DRIVER.set(webDriver);
    }

    public static WebDriver getDriver() {
        return DRIVER.get();
    }

    public static void quitDriver() {
        WebDriver webDriver = DRIVER.get();
        if (webDriver != null) {
            try {
                webDriver.quit();
                LOGGER.info("WebDriver closed cleanly.");
            } finally {
                DRIVER.remove();
            }
        }
    }
}
