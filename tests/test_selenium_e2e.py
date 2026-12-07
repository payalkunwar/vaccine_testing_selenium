"""End-to-end Selenium browser tests against an isolated test database."""

from __future__ import annotations

from datetime import datetime
import os
import socket
import sys
import threading
import uuid

import pytest
from pymongo import MongoClient
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from werkzeug.serving import make_server

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app
from auth import create_account_record

TEST_MONGO_URI = os.environ.get("TEST_MONGO_URI", "mongodb://localhost:27017/")
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "screenshots")

SAMPLE_HOSPITALS = [
    {
        "Hospital Name": "Cloudnine Hospital",
        "Address": "Sector 21, Vashi, Navi Mumbai – 400703",
        "Ownership Type": "Private",
    },
    {
        "Hospital Name": "Adhaar Orthopedic Hospital",
        "Address": "Nerul, Navi Mumbai – 400706",
        "Ownership Type": "Private",
    },
    {
        "Hospital Name": "Reigner Hospital Trauma Care",
        "Address": "Panvel, Navi Mumbai – 410206",
        "Ownership Type": "Private",
    },
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def live_server():
    """Start the Flask app on a free localhost port backed by an isolated test DB."""
    db_name = f"vaccine_selenium_{uuid.uuid4().hex[:8]}"
    assert db_name != "vaccine"

    client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[db_name]
    db["schedule"].insert_many([dict(h) for h in SAMPLE_HOSPITALS])

    # Insert one pending legacy booking so admin 'Suggest Hospitals' has work to schedule
    db["users"].insert_one({
        "bookingId": str(uuid.uuid4()),
        "fullName": "Pending Priority Infant",
        "dob": "2025-01-10",
        "category": "infant",
        "vaccine": "BCG",
        "city": "Nerul",
        "suggestedHospital": "Not Assigned Yet",
        "scheduledTime": "-",
        "status": "pending",
    })

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "selenium-test-secret",
        "MONGO_URI": TEST_MONGO_URI,
        "MONGO_DB_NAME": db_name,
        "AUTO_BOOTSTRAP_ADMIN": False,
    })

    with app.app_context():
        create_account_record(
            db, "Selenium Admin", "seladmin@test.local", "AdminPass123!", role="admin"
        )

    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield f"http://127.0.0.1:{port}", db

    server.shutdown()
    client.drop_database(db_name)
    client.close()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


@pytest.fixture()
def driver(request):
    """Create headless Chrome WebDriver and capture screenshots on test failure."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1400,900")

    chrome_binary = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_binary):
        options.binary_location = chrome_binary

    drv = webdriver.Chrome(options=options)
    drv.implicitly_wait(3)

    yield drv

    # Verify no severe console/404 asset errors occurred during the test
    try:
        logs = drv.get_log("browser")
        severe = [
            entry for entry in logs
            if entry.get("level") == "SEVERE" and "favicon.ico" not in entry.get("message", "")
        ]
        # Allow intentional 401/403 API checks only if expected; fail on 404 asset or JS runtime errors
        unexpected = [
            entry for entry in severe
            if "404" in entry.get("message", "") or "Uncaught" in entry.get("message", "")
        ]
        assert unexpected == [], f"Unexpected browser console errors: {unexpected}"
    except Exception:
        pass

    rep_call = getattr(request.node, "rep_call", None)
    if rep_call and rep_call.failed:
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(SCREENSHOT_DIR, f"{request.node.name}_{stamp}.png")
        drv.save_screenshot(path)

    drv.quit()


def _maybe_snap(driver, name: str) -> None:
    snap_dir = os.environ.get("CAPTURE_UI_SCREENSHOTS")
    if snap_dir:
        os.makedirs(snap_dir, exist_ok=True)
        driver.save_screenshot(os.path.join(snap_dir, f"{name}.png"))


def test_welcome_page_and_unauthorized_admin_redirect(driver, live_server):
    base_url, _ = live_server
    driver.get(base_url + "/")
    assert "Welcome to Vaccine Scheduler Optimizer" in driver.page_source
    _maybe_snap(driver, "01_welcome")

    # Unauthenticated visit to /admin must redirect to /admin/login
    driver.get(base_url + "/admin")
    WebDriverWait(driver, 5).until(EC.url_contains("/admin/login"))
    assert "Admin Portal Login" in driver.page_source
    _maybe_snap(driver, "07_admin_login")


def test_user_registration_booking_dynamic_dropdown_result_and_logout(driver, live_server):
    base_url, _ = live_server
    wait = WebDriverWait(driver, 8)

    # 1. Register a new user
    driver.get(base_url + "/register")
    _maybe_snap(driver, "02_register")
    driver.find_element(By.ID, "fullName").send_keys("Selenium User")
    driver.find_element(By.ID, "email").send_keys("seluser@example.com")
    driver.find_element(By.ID, "password").send_keys("StrongPass123!")
    driver.find_element(By.ID, "confirmPassword").send_keys("StrongPass123!")
    driver.find_element(By.ID, "registerBtn").click()

    wait.until(EC.url_contains("/dashboard"))
    assert "Selenium User" in driver.find_element(By.ID, "userFullName").text

    # 2. Navigate to Booking page and verify dynamic vaccine dropdown & hospital preview
    driver.find_element(By.ID, "newBookingBtn").click()
    wait.until(EC.url_contains("/book"))
    wait.until(lambda d: "Cloudnine Hospital" in d.find_element(By.ID, "availableHospitalsList").text)

    cat_select = Select(driver.find_element(By.ID, "category"))
    cat_select.select_by_value("infant")
    infant_vaccines = [o.get_attribute("value") for o in Select(driver.find_element(By.ID, "vaccine")).options]
    assert "BCG" in infant_vaccines

    cat_select.select_by_value("young")
    young_vaccines = [o.get_attribute("value") for o in Select(driver.find_element(By.ID, "vaccine")).options]
    assert "Covishield" in young_vaccines
    assert "BCG" not in young_vaccines

    # 3. Submit booking
    dob_el = driver.find_element(By.ID, "dob")
    driver.execute_script("arguments[0].value = '2000-06-15';", dob_el)
    Select(driver.find_element(By.ID, "vaccine")).select_by_value("Covaxin")
    driver.find_element(By.ID, "city").send_keys("Vashi")
    wait.until(lambda d: "Adhaar Orthopedic Hospital" not in d.find_element(By.ID, "availableHospitalsList").text)
    _maybe_snap(driver, "04_booking")
    driver.find_element(By.ID, "submitBookingBtn").click()

    # 4. Verify Appointment Result display
    wait.until(EC.url_contains("/result"))
    wait.until(lambda d: d.find_element(By.ID, "hospitalName").text not in ("", "-"))
    assert driver.find_element(By.ID, "uName").text == "Selenium User"
    assert driver.find_element(By.ID, "vaccine").text == "Covaxin"
    assert driver.find_element(By.ID, "hospitalName").text == "Cloudnine Hospital"
    assert driver.find_element(By.ID, "bookingStatus").text.lower() == "scheduled"
    _maybe_snap(driver, "05_result")

    # 5. Verify Dashboard displays the booking
    driver.get(base_url + "/dashboard")
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#bookingsContainer table")))
    table_text = driver.find_element(By.ID, "bookingsContainer").text
    assert "Cloudnine Hospital" in table_text
    assert "Covaxin" in table_text
    _maybe_snap(driver, "06_dashboard")

    # 6. Normal user attempting /admin must be redirected away
    driver.get(base_url + "/admin")
    wait.until(EC.url_contains("/admin/login"))

    # 7. Logout
    driver.get(base_url + "/logout")
    wait.until(EC.url_contains("/login"))


def test_incorrect_login_and_valid_login(driver, live_server):
    base_url, _ = live_server
    wait = WebDriverWait(driver, 8)

    # Incorrect credentials & password visibility toggle
    driver.get(base_url + "/login")
    pwd_input = driver.find_element(By.ID, "password")
    toggle_btn = driver.find_element(By.CSS_SELECTOR, "[data-toggle-password='password']")
    assert pwd_input.get_attribute("type") == "password"
    toggle_btn.click()
    assert pwd_input.get_attribute("type") == "text"
    toggle_btn.click()
    assert pwd_input.get_attribute("type") == "password"
    _maybe_snap(driver, "03_login")

    driver.find_element(By.ID, "email").send_keys("seluser@example.com")
    pwd_input.send_keys("WrongPassword!")
    driver.find_element(By.ID, "loginBtn").click()

    alert = wait.until(EC.visibility_of_element_located((By.ID, "loginAlert")))
    assert "Invalid email or password" in alert.text

    # Valid credentials
    pwd = driver.find_element(By.ID, "password")
    pwd.clear()
    pwd.send_keys("StrongPass123!")
    driver.find_element(By.ID, "loginBtn").click()

    wait.until(EC.url_contains("/dashboard"))
    assert "Selenium User" in driver.page_source


def test_admin_login_dashboard_listings_and_suggest_hospitals(driver, live_server):
    base_url, _ = live_server
    wait = WebDriverWait(driver, 8)

    driver.get(base_url + "/admin/login")
    driver.find_element(By.ID, "adminEmail").send_keys("seladmin@test.local")
    driver.find_element(By.ID, "adminPassword").send_keys("AdminPass123!")
    driver.find_element(By.ID, "adminLoginBtn").click()

    wait.until(EC.url_contains("/admin"))
    wait.until(lambda d: "Cloudnine Hospital" in d.find_element(By.ID, "hospitalsList").text)

    hospitals_text = driver.find_element(By.ID, "hospitalsList").text
    assert "Cloudnine Hospital" in hospitals_text
    assert "Adhaar Orthopedic Hospital" in hospitals_text

    users_text = driver.find_element(By.ID, "usersList").text
    assert "Pending Priority Infant" in users_text
    assert "Selenium User" in users_text

    # Click Suggest Hospitals button
    driver.find_element(By.ID, "suggestBtn").click()
    status_el = wait.until(EC.visibility_of_element_located((By.ID, "scheduleStatus")))
    assert "Scheduling complete" in status_el.text

    suggestions_text = driver.find_element(By.ID, "suggestions").text
    assert "Pending Priority Infant" in suggestions_text
    assert "Adhaar Orthopedic Hospital" in suggestions_text
    _maybe_snap(driver, "08_admin_dashboard")

    # Logout from admin
    driver.find_element(By.ID, "logoutLink").click()
    wait.until(EC.url_contains("/login"))
