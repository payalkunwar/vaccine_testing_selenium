package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.support.ui.ExpectedConditions;

/**
 * Page Object for the authenticated patient dashboard (`/dashboard`).
 */
public class DashboardPage extends BasePage {

    private static final By USER_FULL_NAME = By.id("userFullName");
    private static final By NEW_BOOKING_BTN = By.id("newBookingBtn");
    private static final By BOOKINGS_TABLE = By.cssSelector("#bookingsContainer table");
    private static final By BOOKINGS_CONTAINER = By.id("bookingsContainer");
    private static final By LOGOUT_LINK = By.id("logoutLink");

    public DashboardPage(WebDriver driver) {
        super(driver);
    }

    public void waitForLoaded() {
        waitVisible(USER_FULL_NAME);
        waitVisible(NEW_BOOKING_BTN);
    }

    public String getWelcomeName() {
        return getText(USER_FULL_NAME);
    }

    public BookingPage clickBookAppointment() {
        click(NEW_BOOKING_BTN);
        wait.until(ExpectedConditions.urlContains("/book"));
        BookingPage bookingPage = new BookingPage(driver);
        bookingPage.waitForLoaded();
        waitForSlowMotion();
        return bookingPage;
    }

    public String getBookingsTableText() {
        waitVisible(BOOKINGS_TABLE);
        return getText(BOOKINGS_CONTAINER);
    }

    public void logout() {
        click(LOGOUT_LINK);
        wait.until(ExpectedConditions.urlContains("/login"));
        waitForSlowMotion();
    }
}
