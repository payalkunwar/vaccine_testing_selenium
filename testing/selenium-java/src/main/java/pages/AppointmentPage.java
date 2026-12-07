package pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/**
 * Page Object for the appointment confirmation page (`/result`).
 */
public class AppointmentPage extends BasePage {

    private static final By BOOKING_REF = By.id("bookingRef");
    private static final By BOOKING_STATUS = By.id("bookingStatus");
    private static final By PATIENT_NAME = By.id("uName");
    private static final By CATEGORY = By.id("category");
    private static final By VACCINE = By.id("vaccine");
    private static final By CITY = By.id("city");
    private static final By HOSPITAL_NAME = By.id("hospitalName");
    private static final By SCHEDULE_DATE = By.id("scheduleDate");
    private static final By SCHEDULE_TIME = By.id("scheduleTime");
    private static final By SLOT_REASON = By.id("slotReason");

    public AppointmentPage(WebDriver driver) {
        super(driver);
    }

    public void waitForLoaded() {
        wait.until(d -> {
            String h = d.findElement(HOSPITAL_NAME).getText().trim();
            return !h.isEmpty() && !"-".equals(h);
        });
    }

    public String getBookingReference() {
        return getText(BOOKING_REF);
    }

    public String getStatus() {
        return getText(BOOKING_STATUS);
    }

    public String getPatientName() {
        return getText(PATIENT_NAME);
    }

    public String getCategory() {
        return getText(CATEGORY);
    }

    public String getVaccine() {
        return getText(VACCINE);
    }

    public String getCity() {
        return getText(CITY);
    }

    public String getAssignedHospital() {
        return getText(HOSPITAL_NAME);
    }

    public String getAppointmentDate() {
        return getText(SCHEDULE_DATE);
    }

    public String getAppointmentTime() {
        return getText(SCHEDULE_TIME);
    }

    public String getSlotReason() {
        return getText(SLOT_REASON);
    }
}
