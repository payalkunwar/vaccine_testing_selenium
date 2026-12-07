package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/**
 * Page Object for patient login (`/login`).
 */
public class LoginPage extends BasePage {

    private static final By EMAIL_INPUT = By.id("email");
    private static final By PASSWORD_INPUT = By.id("password");
    private static final By LOGIN_BTN = By.id("loginBtn");
    private static final By LOGIN_ALERT = By.id("loginAlert");
    private static final By ALERT_TEXT = By.cssSelector("#loginAlert [data-alert-text]");

    public LoginPage(WebDriver driver) {
        super(driver);
    }

    public void open(String baseUrl) {
        navigateTo(baseUrl + "/login");
        waitVisible(LOGIN_BTN);
    }

    public DashboardPage login(String email, String password) {
        type(EMAIL_INPUT, email);
        type(PASSWORD_INPUT, password);
        click(LOGIN_BTN);

        wait.until(d -> d.getCurrentUrl().contains("/dashboard") || isAlertDisplayed());
        if (!driver.getCurrentUrl().contains("/dashboard")) {
            throw new IllegalStateException("Login failed on /login: " + getAlertMessage());
        }
        waitForSlowMotion();
        return new DashboardPage(driver);
    }

    public boolean isAlertDisplayed() {
        return driver.findElements(LOGIN_ALERT).stream()
                .anyMatch(el -> el.isDisplayed() && !el.getText().trim().isEmpty());
    }

    public String getAlertMessage() {
        return getText(ALERT_TEXT);
    }
}
