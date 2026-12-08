package utils;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * Captures browser PNG screenshots into testing/screenshots/ and mirrors them
 * under testing/reports/screenshots/ for portable relative ExtentReport paths.
 */
public final class ScreenshotUtils {

    private static final Logger LOGGER = LogManager.getLogger(ScreenshotUtils.class);
    private static final DateTimeFormatter TS_FMT = DateTimeFormatter.ofPattern("yyyyMMdd_HHmmss");

    private ScreenshotUtils() {
    }

    public static String captureScreenshot(WebDriver driver, String testCaseId, String label) {
        if (driver == null) {
            return null;
        }
        try {
            Path dir = Paths.get(ConfigReader.getScreenshotsDir()).toAbsolutePath().normalize();
            Files.createDirectories(dir);
            String safeLabel = label.replaceAll("[^A-Za-z0-9_\\-]", "_");
            String fileName = String.format("%s_%s_%s.png", testCaseId, safeLabel, LocalDateTime.now().format(TS_FMT));
            Path dest = dir.resolve(fileName);

            File src = ((TakesScreenshot) driver).getScreenshotAs(OutputType.FILE);
            Files.copy(src.toPath(), dest, StandardCopyOption.REPLACE_EXISTING);

            Path reportsDir = Paths.get(ConfigReader.getReportsDir()).toAbsolutePath().normalize();
            Path reportScreenshotsDir = reportsDir.resolve("screenshots");
            Files.createDirectories(reportScreenshotsDir);
            Path reportScreenshotDest = reportScreenshotsDir.resolve(fileName);
            if (!dest.equals(reportScreenshotDest)) {
                Files.copy(dest, reportScreenshotDest, StandardCopyOption.REPLACE_EXISTING);
            }

            String relativeReportPath = reportsDir.relativize(reportScreenshotDest).toString().replace('\\', '/');
            LOGGER.info("Captured screenshot: {} (report path: {})", dest, relativeReportPath);
            return relativeReportPath;
        } catch (IOException | RuntimeException e) {
            LOGGER.warn("Failed to capture screenshot for {}: {}", testCaseId, e.getMessage());
            return null;
        }
    }
}
