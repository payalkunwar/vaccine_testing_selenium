package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/**
 * Page Object for the landing page (`/`).
 */
public class HomePage extends BasePage {

    private static final By HERO_TITLE = By.cssSelector("h1.hero-title");
    private static final By WORKFLOW_CARD = By.cssSelector(".workflow-card");
    private static final By LOGIN_BTN = By.id("loginNavBtn");
    private static final By REGISTER_BTN = By.id("registerNavBtn");
    private static final By ADMIN_LOGIN_BTN = By.id("adminLoginNavBtn");
    private static final By POLICY_HEADING = By.id("policyHeading");

    public HomePage(WebDriver driver) {
        super(driver);
    }

    public void open(String baseUrl) {
        navigateTo(baseUrl + "/");
        waitVisible(HERO_TITLE);
    }

    public String getHeroTitleText() {
        return getText(HERO_TITLE);
    }

    public boolean isWorkflowCardDisplayed() {
        return waitVisible(WORKFLOW_CARD).isDisplayed();
    }

    public boolean isLoginButtonDisplayed() {
        return waitVisible(LOGIN_BTN).isDisplayed();
    }

    public boolean isRegisterButtonDisplayed() {
        return waitVisible(REGISTER_BTN).isDisplayed();
    }

    public boolean isPolicySectionDisplayed() {
        return waitVisible(POLICY_HEADING).isDisplayed();
    }

    public LoginPage clickLogin() {
        click(LOGIN_BTN);
        return new LoginPage(driver);
    }

    public RegisterPage clickRegister() {
        click(REGISTER_BTN);
        return new RegisterPage(driver);
    }

    public AdminLoginPage clickAdminLogin() {
        click(ADMIN_LOGIN_BTN);
        return new AdminLoginPage(driver);
    }
}
