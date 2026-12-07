package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.Select;
import org.openqa.selenium.support.ui.WebDriverWait;
import utils.ConfigReader;
import utils.SlowMoUtils;

import java.time.Duration;

/**
 * Base Page Object providing explicit wait, interaction helpers, and centralized slow motion.
 */
public abstract class BasePage {

    protected final WebDriver driver;
    protected final WebDriverWait wait;

    protected BasePage(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, Duration.ofSeconds(ConfigReader.getExplicitWaitSeconds()));
    }

    protected void waitForSlowMotion() {
        SlowMoUtils.waitForSlowMotion();
    }

    protected void navigateTo(String url) {
        driver.get(url);
        waitForSlowMotion();
    }

    protected WebElement waitVisible(By locator) {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(locator));
    }

    protected WebElement waitClickable(By locator) {
        return wait.until(ExpectedConditions.elementToBeClickable(locator));
    }

    protected void click(By locator) {
        waitClickable(locator).click();
        waitForSlowMotion();
    }

    protected void clearField(By locator) {
        waitVisible(locator).clear();
        waitForSlowMotion();
    }

    protected void type(By locator, String text) {
        WebElement el = waitVisible(locator);
        el.clear();
        el.sendKeys(text);
        waitForSlowMotion();
    }

    protected void setDateValue(By locator, String yyyyMmDd) {
        WebElement el = waitVisible(locator);
        ((JavascriptExecutor) driver).executeScript(
                "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
                el, yyyyMmDd
        );
        waitForSlowMotion();
    }

    protected void selectByValue(By locator, String value) {
        Select select = new Select(waitVisible(locator));
        select.selectByValue(value);
        waitForSlowMotion();
    }

    protected String getText(By locator) {
        return waitVisible(locator).getText().trim();
    }

    public String getPageTitle() {
        return driver.getTitle();
    }

    public String getCurrentUrl() {
        return driver.getCurrentUrl();
    }
}
