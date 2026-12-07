package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/**
 * Page Object for patient registration (`/register`).
 */
public class RegisterPage extends BasePage {

    private static final By FULL_NAME_INPUT = By.id("fullName");
    private static final By EMAIL_INPUT = By.id("email");
    private static final By PASSWORD_INPUT = By.id("password");
    private static final By CONFIRM_PASSWORD_INPUT = By.id("confirmPassword");
    private static final By REGISTER_BTN = By.id("registerBtn");
    private static final By REGISTER_ALERT = By.id("registerAlert");
    private static final By ALERT_TEXT = By.cssSelector("#registerAlert [data-alert-text]");

    public RegisterPage(WebDriver driver) {
        super(driver);
    }

    public void open(String baseUrl) {
        navigateTo(baseUrl + "/register");
        waitVisible(REGISTER_BTN);
    }

    public DashboardPage registerUser(String fullName, String email, String password, String confirmPassword) {
        type(FULL_NAME_INPUT, fullName);
        type(EMAIL_INPUT, email);
        type(PASSWORD_INPUT, password);
        type(CONFIRM_PASSWORD_INPUT, confirmPassword);
        click(REGISTER_BTN);

        wait.until(d -> d.getCurrentUrl().contains("/dashboard") || isAlertDisplayed());
        if (!driver.getCurrentUrl().contains("/dashboard")) {
            throw new IllegalStateException("Registration failed on /register: " + getErrorAlert());
        }
        waitForSlowMotion();
        return new DashboardPage(driver);
    }

    public boolean isAlertDisplayed() {
        return driver.findElements(REGISTER_ALERT).stream()
                .anyMatch(el -> el.isDisplayed() && !el.getText().trim().isEmpty());
    }

    public String getErrorAlert() {
        return getText(ALERT_TEXT);
    }
}
