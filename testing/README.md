# STQA Testing Framework — Vaccine Scheduler Optimizer

A complete Software Testing and Quality Assurance (STQA) framework separated from the production Flask application under `testing/`.

---

## 1. Directory Structure

```text
testing/
├── selenium-java/                  # Java + Selenium 4 + TestNG + Maven (POM)
│   ├── pom.xml
│   ├── testng.xml
│   └── src/
│       ├── main/java/
│       │   ├── pages/              # Page Object classes (BasePage, HomePage, LoginPage, RegisterPage,
│       │   │                       # DashboardPage, BookingPage, AppointmentPage, AdminLoginPage, AdminDashboardPage)
│       │   └── utils/              # ConfigReader, TestDataReader, DriverFactory, ScreenshotUtils, MongoTestHelper
│       └── test/
│           ├── java/
│           │   ├── listeners/      # TestListener (ExtentReports + failure screenshots)
│           │   └── tests/          # VaccineSchedulerTests (TC_01 – TC_06)
│           └── resources/          # config.properties, testdata.json, log4j2.xml
├── cypress/                        # Cypress E2E user registration verification
│   ├── package.json
│   ├── cypress.config.js
│   └── e2e/register.cy.js
├── jmeter/                         # Apache JMeter load test plans & CSV payloads
│   ├── 01_application_launch_load.jmx
│   ├── 02_appointment_page_data_load.jmx
│   ├── 03_appointment_booking_load.jmx
│   └── data/booking_payloads.csv
├── scripts/
│   ├── prepare_test_db.py          # Safe isolated vaccine_test DB seeding
│   ├── run_with_test_server.py     # Launches ephemeral Flask test server + executes QA command
│   ├── run_jmeter_all.py           # Runs all 3 JMeter plans against isolated Flask server
│   └── generate_stqa_docs.py       # Generates Excel STQA deliverables
├── documentation/
│   ├── TestCases.xlsx
│   ├── DefectReport.xlsx
│   └── TraceabilityMatrix.xlsx
├── reports/                        # ExtentReport.html & JMeter HTML Dashboards
├── screenshots/                    # Selenium & Cypress PNG captures
├── logs/                           # Log4j2 execution log & JMeter .jtl/.log outputs
└── README.md
```

---

## 2. Database Safety & Isolation

- Production database `vaccine` is **never modified, dropped, or seeded by tests**.
- All Selenium, Cypress, and JMeter runs target the isolated **`vaccine_test`** database (`MONGO_DB_NAME=vaccine_test`).
- `MongoTestHelper.java` and `testing/scripts/*.py` explicitly abort if `MONGO_DB_NAME` resolves to `vaccine`.
- `prepare_test_db.py` / `run_with_test_server.py` copy hospital records read-only from `vaccine.schedule` into `vaccine_test.schedule` and generate ephemeral runtime credentials via environment variables.

---

## 3. Prerequisites

- Python 3.12+ with project `requirements.txt` installed
- MongoDB running locally on `mongodb://localhost:27017/`
- Java 17+ (verified with OpenJDK 23.0.2) and Apache Maven 3.9+
- Google Chrome (managed automatically by Selenium Manager)
- Node.js 20+ (for Cypress)
- Apache JMeter 5.6.3 (for load test execution)

---

## 4. Running Java Selenium Tests (`TC_01` – `TC_06`)

### Automated One-Command Run (Isolated Test Server)

```bash
cd testing/selenium-java
JAVA_HOME=/opt/homebrew/opt/openjdk PATH="/opt/homebrew/opt/openjdk/bin:$PATH" \
  ../../venv/bin/python ../scripts/run_with_test_server.py mvn -B test
```

### Against an Already Running Isolated Test Server (`MONGO_DB_NAME=vaccine_test`)

First start Flask pointed at the isolated `vaccine_test` database (never `vaccine`):

```bash
MONGO_DB_NAME=vaccine_test PORT=5000 FLASK_DEBUG=false ./venv/bin/python app.py
```

Then run Maven directly (the suite verifies `/api/health` is connected to `vaccine_test` and automatically provisions an ephemeral QA admin account inside `vaccine_test` if `QA_ADMIN_EMAIL`/`QA_ADMIN_PASSWORD` are not set):

```bash
cd testing/selenium-java
mvn clean test
```

### Slow-Motion Execution (`slowmo.delay.ms`)

Slow-motion pauses are centralized in `SlowMoUtils.waitForSlowMotion()` (invoked via `BasePage` after page navigations, clicks, typing, dropdown selections, and form submissions) and work in both visible Chrome (`headless=false`) and headless mode (`headless=true`).

- **Default delay:** `slowmo.delay.ms=1000` (1000 ms = 1 second) in `testing/selenium-java/src/test/resources/config.properties`.
- **Increase or decrease via `config.properties`:** Change `slowmo.delay.ms=1500` (slower), `slowmo.delay.ms=300` (faster), or `slowmo.delay.ms=0` (disable slow motion).
- **Override via Maven CLI without editing files:**
  ```bash
  mvn clean test -Dslowmo.delay.ms=500 -Dheadless=false
  ```
- **Override via environment variable:** `SLOWMO_DELAY_MS=500 mvn clean test`.

Generated outputs:
- **Extent HTML Report:** `testing/reports/ExtentReport.html`
- **Log4j2 Log:** `testing/logs/selenium-execution.log`
- **Screenshots:** `testing/screenshots/TC_0*.png`

---

## 5. Running the Cypress User Registration Scenario (`CY_01A` & `CY_01B`)

The Cypress suite (`testing/cypress/e2e/register.cy.js`) verifies:
1. `/api/health` confirms the Flask server is running against the isolated `vaccine_test` database.
2. Empty required-field validation on `/register` (`#fullName`, `#email`, `#password`, `#confirmPassword`) displays the expected `#registerAlert` messages and prevents submission.
3. Registration with a unique timestamped email creates the user (`POST /api/auth/register` -> `201`), redirects to `/dashboard`, and displays the new user profile (`#userFullName`, `#userEmail`, `#userId`).

### Automated Run (Auto-Launched Isolated `vaccine_test` Server)

Running `npm run cy:run` (or `npx cypress run` directly) automatically launches `testing/scripts/run_with_test_server.py --server-only` with `MONGO_DB_NAME=vaccine_test` on an isolated free port, verifies `/api/health` reports `databaseName: "vaccine_test"`, and aborts immediately if `vaccine` is ever detected:

```bash
cd testing/cypress
npm install
npm run cy:run
```

### Against an Already Running Isolated Test Server (`MONGO_DB_NAME=vaccine_test`)

```bash
cd testing/cypress
CYPRESS_BASE_URL=http://127.0.0.1:5000 npm run cy:run
```

> Note: `npm run cy:run` unsets `ELECTRON_RUN_AS_NODE` automatically when run inside an Electron-based IDE terminal.

---

## 6. Running the Three JMeter Load Test Plans

### One-Command Execution of All 3 Scenarios

```bash
./venv/bin/python testing/scripts/run_jmeter_all.py
```

### Individual CLI Execution

```bash
jmeter -n -t testing/jmeter/01_application_launch_load.jmx \
  -l testing/logs/jmeter-scenario1.jtl -e -o testing/reports/jmeter-scenario1 \
  -JHOST=127.0.0.1 -JPORT=5000 -JTHREADS=25 -JRAMP_UP=5 -JLOOPS=4

jmeter -n -t testing/jmeter/02_appointment_page_data_load.jmx \
  -l testing/logs/jmeter-scenario2.jtl -e -o testing/reports/jmeter-scenario2 \
  -JHOST=127.0.0.1 -JPORT=5000 -JTHREADS=20 -JRAMP_UP=5 -JLOOPS=3

jmeter -n -t testing/jmeter/03_appointment_booking_load.jmx \
  -l testing/logs/jmeter-scenario3.jtl -e -o testing/reports/jmeter-scenario3 \
  -JHOST=127.0.0.1 -JPORT=5000 -JTHREADS=20 -JRAMP_UP=5 -JLOOPS=1 \
  -JCSV_PATH=data/booking_payloads.csv
```

### Measured Local Benchmark Summary (`vaccine_test`)

| Scenario | Samples | Errors | Avg Response (ms) | Max (ms) | Throughput (req/s) | Report |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| 1. Application Launch (`/` & `/api/health`) | 200 | 0 (0.00%) | 2.11 | 60.0 | 42.40 | `testing/reports/jmeter-scenario1/index.html` |
| 2. Appointment Page & Vaccine/Hospital Data | 200 | 0 (0.00%) | 20.54 | 314.0 | 41.10 | `testing/reports/jmeter-scenario2/index.html` |
| 3. Concurrent Booking Submissions (`/api/book`) | 60 | 0 (0.00%) | 54.87 | 234.0 | 12.66 | `testing/reports/jmeter-scenario3/index.html` |

---

## 7. STQA Excel Deliverables

Regenerate if needed via:

```bash
python3 testing/scripts/generate_stqa_docs.py
```

- `testing/documentation/TestCases.xlsx`
- `testing/documentation/DefectReport.xlsx`
- `testing/documentation/TraceabilityMatrix.xlsx`

---

## 8. Jenkins CI/CD Pipeline Setup

A declarative pipeline is provided at the repository root in `Jenkinsfile`.

Required Jenkins plugins & credentials before running in Jenkins:
1. **Plugins:** Pipeline, JUnit, HTML Publisher, Credentials Binding.
2. **Credentials (Manage Jenkins -> Credentials):**
   - `vaccine-qa-user` (Username with password): isolated test patient email/password
   - `vaccine-qa-admin` (Username with password): isolated test admin email/password
   - `vaccine-qa-secret-key` (Secret text): Flask test session signing key
3. **Agent tools:** Java 17+, Maven 3.9+, Python 3.12+, MongoDB, Chrome, Node/npm (optional for `RUN_CYPRESS`), Apache JMeter (optional for `RUN_JMETER`).

> Note: Jenkins is not installed in the current local macOS environment, so `Jenkinsfile` is provided ready for CI/CD import and was not executed locally.
