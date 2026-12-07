package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.Select;

import java.util.List;
import java.util.stream.Collectors;

/**
 * Page Object for the appointment booking form (`/book`).
 */
public class BookingPage extends BasePage {

    private static final By BOOKING_FORM = By.id("bookingForm");
    private static final By FULL_NAME_INPUT = By.id("fullName");
    private static final By DOB_INPUT = By.id("dob");
    private static final By CATEGORY_SELECT = By.id("category");
    private static final By VACCINE_SELECT = By.id("vaccine");
    private static final By CITY_INPUT = By.id("city");
    private static final By SUBMIT_BTN = By.id("submitBookingBtn");
    private static final By BOOKING_ALERT = By.id("bookingAlert");
    private static final By ALERT_TEXT = By.cssSelector("#bookingAlert [data-alert-text]");
    private static final By HOSPITAL_LIST = By.id("availableHospitalsList");
    private static final By HOSPITAL_ITEMS = By.cssSelector("#availableHospitalsList .hospital-preview-item h4");

    public BookingPage(WebDriver driver) {
        super(driver);
    }

    public void open(String baseUrl) {
        navigateTo(baseUrl + "/book");
        waitForLoaded();
    }

    public void waitForLoaded() {
        waitVisible(BOOKING_FORM);
        waitVisible(CATEGORY_SELECT);
        waitVisible(VACCINE_SELECT);
        wait.until(d -> !d.findElements(HOSPITAL_ITEMS).isEmpty()
                || d.findElement(HOSPITAL_LIST).getText().contains("No hospitals"));
    }

    public void clearFullName() {
        clearField(FULL_NAME_INPUT);
    }

    public void enterFullName(String name) {
        type(FULL_NAME_INPUT, name);
    }

    public void enterDob(String yyyyMmDd) {
        setDateValue(DOB_INPUT, yyyyMmDd);
    }

    public void selectCategory(String categoryValue) {
        selectByValue(CATEGORY_SELECT, categoryValue);
    }

    public String getSelectedCategory() {
        return new Select(waitVisible(CATEGORY_SELECT)).getFirstSelectedOption().getAttribute("value");
    }

    public boolean isVaccineDropdownEnabled() {
        return waitVisible(VACCINE_SELECT).isEnabled();
    }

    public List<String> getVaccineOptions() {
        Select select = new Select(waitVisible(VACCINE_SELECT));
        return select.getOptions().stream()
                .map(opt -> opt.getAttribute("value"))
                .collect(Collectors.toList());
    }

    public String getSelectedVaccine() {
        return new Select(waitVisible(VACCINE_SELECT)).getFirstSelectedOption().getAttribute("value");
    }

    public void selectVaccine(String vaccineValue) {
        selectByValue(VACCINE_SELECT, vaccineValue);
    }

    public void enterCity(String city) {
        type(CITY_INPUT, city);
        wait.until(d -> d.findElement(HOSPITAL_LIST).isDisplayed());
    }

    public List<String> getAvailableHospitalNames() {
        waitVisible(HOSPITAL_LIST);
        return driver.findElements(HOSPITAL_ITEMS).stream()
                .map(WebElement::getText)
                .map(String::trim)
                .collect(Collectors.toList());
    }

    public void clickSubmitExpectingValidationError() {
        click(SUBMIT_BTN);
        waitVisible(BOOKING_ALERT);
    }

    public String getValidationMessage() {
        waitVisible(BOOKING_ALERT);
        return getText(ALERT_TEXT);
    }

    public AppointmentPage submitValidBooking() {
        click(SUBMIT_BTN);
        wait.until(ExpectedConditions.urlContains("/result"));
        AppointmentPage page = new AppointmentPage(driver);
        page.waitForLoaded();
        waitForSlowMotion();
        return page;
    }
}
