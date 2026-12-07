"""Generate formatted STQA Excel deliverables under testing/documentation/."""

from __future__ import annotations

import os
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

DOC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "documentation"))

HEADER_FILL = PatternFill("solid", fgColor="0F5C5E")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
SUBHEADER_FILL = PatternFill("solid", fgColor="E6F2F2")
PASS_FILL = PatternFill("solid", fgColor="ECFDF5")
PASS_FONT = Font(name="Calibri", size=10, bold=True, color="065F46")
INFO_FILL = PatternFill("solid", fgColor="F8FAFC")
BODY_FONT = Font(name="Calibri", size=10, color="111827")
THIN_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)


def _style_sheet(ws, col_widths: dict[int, int], status_col: int | None = None):
    ws.freeze_panes = "A2"
    ws.views.sheetView[0].showGridLines = True

    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    for row_idx, row in enumerate(ws.iter_rows(), start=1):
        for col_idx, cell in enumerate(row, start=1):
            cell.border = THIN_BORDER
            if row_idx == 1:
                cell.fill = HEADER_FILL
                cell.font = HEADER_FONT
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.font = BODY_FONT
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if status_col and col_idx == status_col and str(cell.value).strip().lower() == "passed":
                    cell.fill = PASS_FILL
                    cell.font = PASS_FONT
        ws.row_dimensions[row_idx].height = 28 if row_idx == 1 else 42


def build_test_cases_workbook():
    wb = Workbook()
    ws = wb.active
    ws.title = "TestCases"

    headers = [
        "Test Case ID",
        "Module",
        "Test Title",
        "Test Type",
        "Priority",
        "Preconditions",
        "Test Steps",
        "Test Data",
        "Expected Result",
        "Actual Result",
        "Execution Status",
        "Evidence / Artifact",
    ]
    ws.append(headers)

    rows = [
        [
            "TC_01",
            "Landing Page",
            "Verify Application Launch",
            "Functional / UI (Selenium Java)",
            "High",
            "Flask server running against isolated vaccine_test DB.",
            "1. Launch Chrome.\n2. Navigate to /.\n3. Wait for hero title and workflow card.\n4. Verify title, login/register buttons, policy table, and zero error pages.",
            "URL: http://127.0.0.1:<port>/",
            "Landing page loads cleanly with title 'Welcome to Vaccine Scheduler Optimizer' and all primary actions visible.",
            "Page loaded in 504 ms with all expected UI elements visible and zero server errors.",
            "Passed",
            "testing/screenshots/TC_01_Application_Launch_*.png",
        ],
        [
            "TC_02",
            "Appointment Booking",
            "Verify Empty Form Submission",
            "Negative / Validation (Selenium Java)",
            "High",
            "Authenticated patient on /book.",
            "1. Clear Full Name and leave DOB/City empty.\n2. Click Request Slot.\n3. Observe alert.\n4. Restore Full Name, keep DOB empty, click Request Slot.\n5. Check vaccine_test.users count.",
            "fullName='', dob='', city=''",
            "JS validation prevents submission, displays inline alert messages, stays on /book, and inserts 0 records.",
            "Displayed 'Please enter a valid patient full name.' and 'Please select a valid date of birth.'; DB count unchanged.",
            "Passed",
            "testing/screenshots/TC_02_Empty_Form_Validation_*.png",
        ],
        [
            "TC_03",
            "Appointment Booking",
            "Verify Vaccine Dropdown",
            "Functional / UI (Selenium Java)",
            "High",
            "Authenticated patient on /book.",
            "1. Verify #vaccine is enabled.\n2. Select category 'infant'.\n3. Retrieve all options.\n4. Compare against expected mapping.\n5. Select 'BCG'.",
            "category='infant', vaccine='BCG'",
            "Dropdown is enabled, lists exact 10 infant vaccines, excludes 'Sputnik', and selects 'BCG'.",
            "Matched exact 10 infant vaccines [BCG, OPV, IPV, DTwP, Hepatitis B, Hib, Rotavirus, MMR, Varicella, Corbevax].",
            "Passed",
            "testing/screenshots/TC_03_Vaccine_Dropdown_*.png",
        ],
        [
            "TC_04",
            "Appointment Booking",
            "Verify Category Change",
            "Dynamic UI (Selenium Java)",
            "High",
            "Authenticated patient on /book.",
            "1. Select 'infant' + 'BCG'.\n2. Switch sequentially through infant, senior, elder, young.\n3. Verify options update and stale 'BCG' is removed on non-infant tiers.",
            "Categories: infant, senior, elder, young",
            "Vaccine options dynamically update per category with zero stale options retained.",
            "All 4 categories updated dropdown options accurately; 'BCG' cleared on senior, elder, and young.",
            "Passed",
            "testing/screenshots/TC_04_Category_Change_*.png",
        ],
        [
            "TC_05",
            "Appointment Booking",
            "Verify Booking Submission",
            "E2E / DB Persistence (Selenium Java)",
            "Critical",
            "Authenticated patient on /book; hospitals present in vaccine_test.schedule.",
            "1. Fill Full Name, DOB, category='young', vaccine='Covaxin', city='Vashi'.\n2. Verify available hospitals preview.\n3. Submit booking.\n4. Verify /result confirmation and MongoDB vaccine_test.users.",
            "Aarav Sharma, 1998-04-12, young, Covaxin, Vashi",
            "Confirmation displays assigned Vashi hospital, date, time, status='scheduled'; 1 record persisted in vaccine_test.users.",
            "Assigned Cloudnine Hospital with valid slot; confirmed 1 record persisted in vaccine_test.users.",
            "Passed",
            "testing/screenshots/TC_05_Booking_Confirmation_*.png",
        ],
        [
            "TC_06",
            "Admin DSA Scheduling",
            "Verify Appointment Schedule",
            "E2E / DSA Verification (Selenium Java)",
            "Critical",
            "4 pending bookings (young, elder, senior, infant) in Nerul inside vaccine_test.users; admin account authenticated.",
            "1. Log in at /admin/login.\n2. Click 'Suggest Hospitals' (#suggestBtn).\n3. Wait for #scheduleStatus.\n4. Verify priority order, operating hours (09:00-17:00), no duplicate hospital slots, and capacity limits in MongoDB.",
            "4 Nerul pending bookings across all 4 tiers",
            "All 4 scheduled in strict infant->senior->elder->young order within 09:00-17:00 without exceeding capacity.",
            "4 newly scheduled; heap log ordered infant->senior->elder->young; all slots valid and conflict-free.",
            "Passed",
            "testing/screenshots/TC_06_Admin_Scheduled_Output_*.png",
        ],
        [
            "CY_01",
            "User Registration",
            "Verify User Registration & Empty Field Validation",
            "E2E (Cypress 16.5.0)",
            "Critical",
            "Flask server running against isolated vaccine_test database.",
            "1. Verify /api/health uses vaccine_test.\n2. Visit /register and submit empty fields sequentially -> verify #registerAlert validation.\n3. Fill unique fullName, email, password, confirmPassword.\n4. Submit and intercept POST /api/auth/register -> 201.\n5. Verify redirect to /dashboard and user profile.",
            "Unique timestamped email + runtime password",
            "Empty submissions blocked on /register; valid unique registration returns 201 and redirects to /dashboard.",
            "2/2 specs passed in 3s (CY_01A 1453ms, CY_01B 1636ms); redirected to /dashboard with new user profile.",
            "Passed",
            "testing/screenshots/cypress/register.cy.js/CY_01_Register_*.png",
        ],
        [
            "JM_01",
            "Performance",
            "Application Launch Load Test",
            "Load / Performance (JMeter 5.6.3)",
            "Medium",
            "Isolated Flask server running with vaccine_test DB.",
            "Execute 01_application_launch_load.jmx with 25 threads, 5s ramp-up, 4 loops (GET /, GET /api/health).",
            "THREADS=25, RAMP_UP=5, LOOPS=4 (200 samples)",
            "Low latency and 0% error rate under concurrent landing requests.",
            "200 samples, 0.00% error, Avg 2.11 ms, Max 60 ms, Throughput 42.40 req/s.",
            "Passed",
            "testing/reports/jmeter-scenario1/index.html",
        ],
        [
            "JM_02",
            "Performance",
            "Appointment Page & Vaccine Data Load Test",
            "Load / Performance (JMeter 5.6.3)",
            "Medium",
            "Isolated Flask server running with vaccine_test DB.",
            "Execute 02_appointment_page_data_load.jmx with 20 threads, 5s ramp-up, 3 loops (/api/auth/register once, GET /book, /api/metadata, /api/hospitals/available).",
            "THREADS=20, RAMP_UP=5, LOOPS=3 (200 samples)",
            "All metadata and hospital availability endpoints remain fast with 0% errors.",
            "200 samples, 0.00% error, Avg 20.54 ms (/book 5.52 ms, /api/hospitals/available 5.57 ms), Throughput 41.10 req/s.",
            "Passed",
            "testing/reports/jmeter-scenario2/index.html",
        ],
        [
            "JM_03",
            "Performance",
            "Appointment Booking Load Test",
            "Load / Performance (JMeter 5.6.3)",
            "High",
            "Isolated Flask server running with vaccine_test DB; unique payloads CSV.",
            "Execute 03_appointment_booking_load.jmx with 20 concurrent applicants submitting unique bookings via POST /api/book.",
            "booking_payloads.csv, THREADS=20, LOOPS=1 (60 samples)",
            "All unique bookings accepted (201) and retrievable (200) with 0% failure.",
            "60 samples, 0.00% error, POST /api/book Avg 8.60 ms, GET /api/bookings Avg 4.45 ms, Throughput 12.66 req/s.",
            "Passed",
            "testing/reports/jmeter-scenario3/index.html",
        ],
    ]

    for row in rows:
        ws.append(row)

    widths = {
        1: 14, 2: 20, 3: 28, 4: 26, 5: 12, 6: 32,
        7: 42, 8: 28, 9: 36, 10: 38, 11: 16, 12: 38,
    }
    _style_sheet(ws, widths, status_col=11)
    wb.save(os.path.join(DOC_DIR, "TestCases.xlsx"))


def build_defect_report_workbook():
    wb = Workbook()
    ws = wb.active
    ws.title = "DefectReport"

    headers = [
        "Defect ID",
        "Test Case ID",
        "Defect Title",
        "Description",
        "Steps to Reproduce",
        "Expected Result",
        "Actual Result",
        "Severity",
        "Priority",
        "Environment",
        "Screenshot / Evidence",
        "Status",
    ]
    ws.append(headers)

    # Honest reporting: 0 application defects discovered in the current tested build
    ws.append([
        "NONE-001",
        "TC_01 - TC_06, CY_01, JM_01 - JM_03",
        "No Application Defects Identified",
        "All 6 Java Selenium functional tests, 1 Cypress E2E registration spec (2 tests), and 3 JMeter performance scenarios executed against the current Flask + MongoDB build passed with 0 failures and 0.00% HTTP errors.",
        "Execute full STQA suite per testing/README.md against isolated vaccine_test DB.",
        "All functional, validation, DSA scheduling, authentication, and load assertions pass.",
        "All executed tests passed; no open application defects observed.",
        "Low",
        "Low",
        "macOS 26.7.3 | Python 3.14 / Flask 3.1.3 | MongoDB 8.0 | OpenJDK 23 | Chrome 158",
        "testing/reports/ExtentReport.html; testing/reports/jmeter-scenario*/index.html",
        "Closed / No Defects",
    ])

    widths = {
        1: 14, 2: 24, 3: 30, 4: 42, 5: 34, 6: 32,
        7: 32, 8: 12, 9: 12, 10: 32, 11: 36, 12: 18,
    }
    _style_sheet(ws, widths)

    # Second tab documenting QA Automation Script Fixes resolved during test development
    ws2 = wb.create_sheet("Automation_Script_Fixes")
    ws2.append([
        "Issue ID",
        "Component",
        "Observation During QA Setup",
        "Root Cause",
        "Resolution Applied",
        "Verified After Fix",
    ])
    ws2.append([
        "QA-ENV-01",
        "Cypress E2E (register.cy.js)",
        "Electron rejected `--no-sandbox` when `ELECTRON_RUN_AS_NODE=1` was inherited from parent IDE shell.",
        "Parent Electron/IDE shell exported `ELECTRON_RUN_AS_NODE=1`, forcing Cypress Electron binary to run as plain Node.",
        "Popped `ELECTRON_RUN_AS_NODE` in `run_with_test_server.py` and implemented `register.cy.js` against `/register`.",
        "Passed (2/2 in 3s)",
    ])
    ws2.append([
        "QA-ENV-02",
        "JMeter Plans (01-03 .jmx)",
        "JMeter LoopController iterated infinitely on initial run.",
        "`LoopController.continue_forever` was omitted and `${LOOPS}` referenced User Defined Variables before ThreadGroup initialization.",
        "Set `<boolProp name='LoopController.continue_forever'>false</boolProp>` and `${__P(LOOPS,...)}` directly on LoopController.",
        "Passed (0.00% error across all 3 scenarios)",
    ])
    _style_sheet(ws2, {1: 14, 2: 26, 3: 40, 4: 40, 5: 42, 6: 24})

    wb.save(os.path.join(DOC_DIR, "DefectReport.xlsx"))


def build_traceability_matrix_workbook():
    wb = Workbook()
    ws = wb.active
    ws.title = "TraceabilityMatrix"

    headers = [
        "Requirement ID",
        "Requirement Description",
        "Test Case ID",
        "Test Scenario",
        "Test Type",
        "Expected Result",
        "Execution Status",
        "Defect ID",
    ]
    ws.append(headers)

    rows = [
        ["REQ-01", "Application launches cleanly and serves the landing page with navigation actions and priority policy.", "TC_01", "Verify Application Launch", "Automated UI (Selenium Java)", "Landing page renders with title, workflow pipeline, and no HTTP error.", "Passed", "None"],
        ["REQ-02", "Booking form prevents empty/invalid submissions and avoids invalid database writes.", "TC_02", "Verify Empty Form Submission", "Automated Negative (Selenium Java)", "Validation alert shown; browser stays on /book; 0 DB insertions.", "Passed", "None"],
        ["REQ-03", "Booking page populates vaccine dropdown accurately for the selected age category.", "TC_03", "Verify Vaccine Dropdown", "Automated UI (Selenium Java)", "Dropdown enabled; displays exact mapped vaccines for infant category.", "Passed", "None"],
        ["REQ-04", "Changing age category dynamically refreshes vaccine options and removes stale values.", "TC_04", "Verify Category Change", "Automated Dynamic UI (Selenium Java)", "Dropdown updates cleanly across infant, senior, elder, and young.", "Passed", "None"],
        ["REQ-05", "Valid booking submission matches a city hospital, confirms appointment, and persists to MongoDB.", "TC_05", "Verify Booking Submission", "Automated E2E + DB (Selenium Java)", "Result confirmation displays hospital/slot; 1 record saved in vaccine_test.", "Passed", "None"],
        ["REQ-06", "Admin scheduling executes Python Min-Heap DSA priority queue respecting capacity and operating hours.", "TC_06", "Verify Appointment Schedule", "Automated E2E + DSA (Selenium Java)", "Appointments scheduled infant->senior->elder->young within 09:00-17:00 without overbooking.", "Passed", "None"],
        ["REQ-07", "New patients can register with unique email & validation and access protected dashboard.", "CY_01", "Verify User Registration & Validation", "Automated E2E (Cypress)", "Empty fields rejected on /register; unique registration returns 201 and redirects to /dashboard.", "Passed", "None"],
        ["REQ-08", "Landing and health endpoints sustain concurrent initial user traffic with low latency.", "JM_01", "Application Launch Load Test", "Performance / Load (JMeter)", "0% error rate across 200 requests (25 concurrent users).", "Passed", "None"],
        ["REQ-09", "Appointment booking page and hospital/vaccine metadata endpoints handle concurrent data loads.", "JM_02", "Appointment Page & Data Load Test", "Performance / Load (JMeter)", "0% error rate across 200 requests (20 concurrent users).", "Passed", "None"],
        ["REQ-10", "Concurrent unique booking submissions succeed without database contention or failures.", "JM_03", "Appointment Booking Load Test", "Performance / Load (JMeter)", "201 Created and 200 OK across 20 concurrent booking submissions.", "Passed", "None"],
    ]

    for row in rows:
        ws.append(row)

    _style_sheet(ws, {1: 15, 2: 46, 3: 14, 4: 30, 5: 28, 6: 40, 7: 16, 8: 12}, status_col=7)

    # Coverage Summary sheet
    ws2 = wb.create_sheet("CoverageSummary")
    ws2.append(["Metric", "Value"])
    ws2.append(["Total Mapped Requirements", 10])
    ws2.append(["Requirements Tested", 10])
    ws2.append(["Requirements Untested", 0])
    ws2.append(["Tests Passed", 10])
    ws2.append(["Tests Failed", 0])
    ws2.append(["Tests Blocked / Skipped", 0])
    ws2.append(["Requirement Coverage (%)", "100%"])
    _style_sheet(ws2, {1: 30, 2: 20})

    wb.save(os.path.join(DOC_DIR, "TraceabilityMatrix.xlsx"))


def main():
    os.makedirs(DOC_DIR, exist_ok=True)
    build_test_cases_workbook()
    build_defect_report_workbook()
    build_traceability_matrix_workbook()
    print("Generated Excel STQA artifacts in:", DOC_DIR)


if __name__ == "__main__":
    main()
