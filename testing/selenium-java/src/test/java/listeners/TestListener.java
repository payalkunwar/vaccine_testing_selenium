package listeners;

import com.aventstack.extentreports.ExtentReports;
import com.aventstack.extentreports.ExtentTest;
import com.aventstack.extentreports.MediaEntityBuilder;
import com.aventstack.extentreports.Status;
import com.aventstack.extentreports.reporter.ExtentSparkReporter;
import com.aventstack.extentreports.reporter.configuration.Theme;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.openqa.selenium.WebDriver;
import org.testng.ITestContext;
import org.testng.ITestListener;
import org.testng.ITestResult;
import utils.ConfigReader;
import utils.DriverFactory;
import utils.ScreenshotUtils;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * TestNG listener generating Extent HTML Reports and capturing failure screenshots.
 */
public class TestListener implements ITestListener {

    private static final Logger LOGGER = LogManager.getLogger(TestListener.class);
    private static ExtentReports extent;
    private static final ThreadLocal<ExtentTest> CURRENT_TEST = new ThreadLocal<>();

    public static ExtentTest getCurrentTest() {
        return CURRENT_TEST.get();
    }

    @Override
    public void onStart(ITestContext context) {
        try {
            Path reportsDir = Paths.get(ConfigReader.getReportsDir()).toAbsolutePath().normalize();
            Files.createDirectories(reportsDir);
            Path reportFile = reportsDir.resolve("ExtentReport.html");

            ExtentSparkReporter spark = new ExtentSparkReporter(reportFile.toString());
            spark.config().setTheme(Theme.STANDARD);
            spark.config().setDocumentTitle("Vaccine Scheduler Optimizer - STQA Report");
            spark.config().setReportName("Java Selenium Automated Test Execution Report");
            spark.config().enableOfflineMode(true);

            extent = new ExtentReports();
            extent.attachReporter(spark);
            extent.setSystemInfo("Application", "Vaccine Scheduler Optimizer");
            extent.setSystemInfo("Base URL", ConfigReader.getBaseUrl());
            extent.setSystemInfo("Test Database", ConfigReader.getMongoTestDb());
            extent.setSystemInfo("Browser", ConfigReader.getBrowser());
            extent.setSystemInfo("Headless", String.valueOf(ConfigReader.isHeadless()));
            LOGGER.info("Initialized ExtentReports at {}", reportFile);
        } catch (IOException e) {
            LOGGER.error("Unable to initialize ExtentReports directory: {}", e.getMessage());
        }
    }

    @Override
    public void onTestStart(ITestResult result) {
        String name = result.getMethod().getMethodName();
        String description = result.getMethod().getDescription();
        ExtentTest test = extent.createTest(name, description == null ? "" : description);
        test.assignCategory("STQA-Selenium");
        CURRENT_TEST.set(test);
        LOGGER.info("===== START TEST: {} ({}) =====", name, description);
    }

    @Override
    public void onTestSuccess(ITestResult result) {
        ExtentTest test = CURRENT_TEST.get();
        long durationMs = result.getEndMillis() - result.getStartMillis();
        if (test != null) {
            test.log(Status.PASS, String.format("Test passed in %d ms.", durationMs));
        }
        LOGGER.info("===== PASS TEST: {} ({} ms) =====", result.getMethod().getMethodName(), durationMs);
        CURRENT_TEST.remove();
    }

    @Override
    public void onTestFailure(ITestResult result) {
        String name = result.getMethod().getMethodName();
        long durationMs = result.getEndMillis() - result.getStartMillis();
        Throwable throwable = result.getThrowable();
        LOGGER.error("===== FAIL TEST: {} ({} ms) =====", name, durationMs, throwable);

        ExtentTest test = CURRENT_TEST.get();
        WebDriver driver = DriverFactory.getDriver();
        String screenshotPath = ScreenshotUtils.captureScreenshot(driver, extractTcId(name), "FAILED");

        if (test != null) {
            test.log(Status.FAIL, throwable);
            if (screenshotPath != null) {
                try {
                    test.fail("Failure screenshot attached:",
                            MediaEntityBuilder.createScreenCaptureFromPath(screenshotPath).build());
                } catch (RuntimeException e) {
                    LOGGER.warn("Could not attach screenshot to ExtentReport: {}", e.getMessage());
                }
            }
        }
        CURRENT_TEST.remove();
    }

    @Override
    public void onTestSkipped(ITestResult result) {
        String name = result.getMethod().getMethodName();
        LOGGER.warn("===== SKIP TEST: {} =====", name);
        ExtentTest test = CURRENT_TEST.get();
        if (test != null) {
            test.log(Status.SKIP, result.getThrowable() != null
                    ? result.getThrowable().getMessage()
                    : "Test skipped.");
        }
        CURRENT_TEST.remove();
    }

    @Override
    public void onFinish(ITestContext context) {
        if (extent != null) {
            extent.flush();
            LOGGER.info("Flushed ExtentReports HTML report.");
        }
    }

    private String extractTcId(String methodName) {
        if (methodName != null && methodName.toLowerCase().startsWith("tc")) {
            return methodName.substring(0, Math.min(4, methodName.length())).toUpperCase();
        }
        return methodName;
    }
}
