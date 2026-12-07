package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.support.ui.ExpectedConditions;

/**
 * Page Object for the Hospital Operations Admin Dashboard (`/admin`).
 */
public class AdminDashboardPage extends BasePage {

    private static final By SUGGEST_BTN = By.id("suggestBtn");
    private static final By SCHEDULE_STATUS = By.id("scheduleStatus");
    private static final By SCHEDULE_STATUS_TEXT = By.cssSelector("#scheduleStatus [data-alert-text]");
    private static final By SUGGESTIONS_LOG = By.id("suggestions");
    private static final By HOSPITALS_LIST = By.id("hospitalsList");
    private static final By USERS_LIST = By.id("usersList");
    private static final By STAT_SCHEDULED = By.id("statScheduled");
    private static final By STAT_TOTAL_HOSPITALS = By.id("statTotalHospitals");
    private static final By LOGOUT_LINK = By.id("logoutLink");

    public AdminDashboardPage(WebDriver driver) {
        super(driver);
    }

    public void waitForLoaded() {
        waitVisible(SUGGEST_BTN);
        wait.until(d -> !"-".equals(d.findElement(STAT_TOTAL_HOSPITALS).getText().trim()));
        wait.until(d -> {
            String hospitalsText = d.findElement(HOSPITALS_LIST).getText();
            return !hospitalsText.contains("Loading hospitals...");
        });
        wait.until(d -> {
            String usersText = d.findElement(USERS_LIST).getText();
            return !usersText.contains("Loading appointments...");
        });
    }

    public void clickSuggestHospitals() {
        click(SUGGEST_BTN);
        waitVisible(SCHEDULE_STATUS);
        wait.until(d -> d.findElement(SUGGEST_BTN).isEnabled());
        waitForLoaded();
    }

    public String getScheduleStatusMessage() {
        return getText(SCHEDULE_STATUS_TEXT);
    }

    public String getSuggestionsLogText() {
        return getText(SUGGESTIONS_LOG);
    }

    public String getHospitalsTableText() {
        return getText(HOSPITALS_LIST);
    }

    public String getUsersTableText() {
        return getText(USERS_LIST);
    }

    public int getScheduledStatCount() {
        return Integer.parseInt(getText(STAT_SCHEDULED));
    }

    public void logout() {
        click(LOGOUT_LINK);
        wait.until(ExpectedConditions.urlContains("/login"));
        waitForSlowMotion();
    }
}
