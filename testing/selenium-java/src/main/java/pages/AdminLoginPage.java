package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/**
 * Page Object for administrator login (`/admin/login`).
 */
public class AdminLoginPage extends BasePage {

    private static final By EMAIL_INPUT = By.id("adminEmail");
    private static final By PASSWORD_INPUT = By.id("adminPassword");
    private static final By LOGIN_BTN = By.id("adminLoginBtn");
    private static final By ALERT = By.id("adminLoginAlert");
    private static final By ALERT_TEXT = By.cssSelector("#adminLoginAlert [data-alert-text]");

    public AdminLoginPage(WebDriver driver) {
        super(driver);
    }

    public void open(String baseUrl) {
        navigateTo(baseUrl + "/admin/login");
        waitVisible(LOGIN_BTN);
    }

    public AdminDashboardPage loginAsAdmin(String email, String password) {
        type(EMAIL_INPUT, email);
        type(PASSWORD_INPUT, password);
        click(LOGIN_BTN);

        wait.until(d -> isAdminDashboardUrl(d.getCurrentUrl()) || isAlertDisplayed());
        if (!isAdminDashboardUrl(driver.getCurrentUrl())) {
            throw new IllegalStateException("Admin login failed: " + getAlertMessage());
        }
        AdminDashboardPage dashboard = new AdminDashboardPage(driver);
        dashboard.waitForLoaded();
        waitForSlowMotion();
        return dashboard;
    }

    private boolean isAdminDashboardUrl(String url) {
        return url != null && (url.endsWith("/admin") || url.endsWith("/admin/"));
    }

    public boolean isAlertDisplayed() {
        return driver.findElements(ALERT).stream()
                .anyMatch(el -> el.isDisplayed() && !el.getText().trim().isEmpty());
    }

    public String getAlertMessage() {
        return getText(ALERT_TEXT);
    }
}
