package utils;

/**
 * Centralized slow-motion pause helper for observable Selenium execution.
 */
public final class SlowMoUtils {

    private SlowMoUtils() {
    }

    /**
     * Pause execution for the configured `slowmo.delay.ms` duration (default 1000 ms).
     * Does nothing when the configured delay is 0 ms or negative.
     */
    public static void waitForSlowMotion() {
        long delayMs = ConfigReader.getSlowMoDelayMs();
        if (delayMs <= 0) {
            return;
        }
        try {
            Thread.sleep(delayMs);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
