pipeline {
    agent any

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    parameters {
        booleanParam(name: 'RUN_CYPRESS', defaultValue: true, description: 'Execute Cypress User Registration E2E test')
        booleanParam(name: 'RUN_JMETER', defaultValue: true, description: 'Execute JMeter load test scenarios')
        string(name: 'TEST_PORT', defaultValue: '5055', description: 'Isolated Flask QA server port')
        string(name: 'MONGO_TEST_DB', defaultValue: 'vaccine_test', description: 'Isolated MongoDB test database (never vaccine)')
    }

    environment {
        JAVA_HOME = '/opt/homebrew/opt/openjdk'
        PATH = "/opt/homebrew/opt/openjdk/bin:/opt/homebrew/bin:/usr/local/bin:${env.PATH}"
        MONGO_URI = 'mongodb://localhost:27017/'
        MONGO_DB_NAME = "${params.MONGO_TEST_DB}"
        TEST_PORT = "${params.TEST_PORT}"
        BASE_URL = "http://127.0.0.1:${params.TEST_PORT}"
        CYPRESS_BASE_URL = "http://127.0.0.1:${params.TEST_PORT}"
    }

    stages {
        stage('1. Checkout Source Code') {
            steps {
                checkout scm
            }
        }

        stage('2. Verify Toolchain & Environment') {
            steps {
                sh '''
                    set -e
                    if [ "${MONGO_DB_NAME}" != "vaccine_test" ]; then
                        echo "ERROR: Only vaccine_test database is allowed. Aborting."
                        exit 1
                    fi
                    which java
                    java -version
                    which mvn
                    mvn -version
                    which python3
                    python3 --version
                    which node
                    node -v
                    npm -v
                '''
            }
        }

        stage('3. Build Java Selenium Automation') {
            steps {
                dir('testing/selenium-java') {
                    sh 'mvn -B test-compile'
                }
            }
        }

        stage('4. Prepare Isolated Test DB & Start Application') {
            steps {
                withCredentials([
                    usernamePassword(credentialsId: 'vaccine-qa-user', usernameVariable: 'QA_USER_EMAIL', passwordVariable: 'QA_USER_PASSWORD'),
                    usernamePassword(credentialsId: 'vaccine-qa-admin', usernameVariable: 'QA_ADMIN_EMAIL', passwordVariable: 'QA_ADMIN_PASSWORD'),
                    string(credentialsId: 'vaccine-qa-secret-key', variable: 'SECRET_KEY')
                ]) {
                    sh '''
                        set -e
                        mkdir -p testing/logs
                        python3 -m venv .ci-venv
                        .ci-venv/bin/pip install -q -r requirements.txt
                        .ci-venv/bin/python testing/scripts/prepare_test_db.py
                        PORT="${TEST_PORT}" FLASK_DEBUG=false nohup .ci-venv/bin/python app.py > testing/logs/ci-flask.log 2>&1 &
                        echo $! > .ci-flask.pid
                        for i in $(seq 1 20); do
                          HEALTH_JSON=$(curl -sf "${BASE_URL}/api/health" || true)
                          if [ -n "${HEALTH_JSON}" ]; then
                            ACTIVE_DB=$(printf '%s' "${HEALTH_JSON}" | python3 -c "import sys, json; print(json.load(sys.stdin).get('databaseName', ''))")
                            if [ "${ACTIVE_DB}" != "${MONGO_DB_NAME}" ]; then
                              echo "ERROR: Flask connected to '${ACTIVE_DB}', expected '${MONGO_DB_NAME}'."
                              exit 1
                            fi
                            echo "Flask QA server ready on ${BASE_URL} (databaseName=${ACTIVE_DB})"
                            exit 0
                          fi
                          sleep 1
                        done
                        echo "Flask QA server failed to start"
                        exit 1
                    '''
                }
            }
        }

        stage('5. Run Java Selenium TestNG Suite (TC_01 - TC_06)') {
            steps {
                withCredentials([
                    usernamePassword(credentialsId: 'vaccine-qa-user', usernameVariable: 'QA_USER_EMAIL', passwordVariable: 'QA_USER_PASSWORD'),
                    usernamePassword(credentialsId: 'vaccine-qa-admin', usernameVariable: 'QA_ADMIN_EMAIL', passwordVariable: 'QA_ADMIN_PASSWORD')
                ]) {
                    dir('testing/selenium-java') {
                        sh 'mvn -B test -Dheadless=true -Dbase.url="${BASE_URL}"'
                    }
                }
            }
        }

        stage('6. Publish Extent Reports & TestNG Results') {
            steps {
                junit allowEmptyResults: true, testResults: 'testing/selenium-java/target/surefire-reports/junitreports/*.xml'
                publishHTML(target: [
                    allowMissing: true,
                    alwaysLinkToLastBuild: true,
                    keepAll: true,
                    reportDir: 'testing/reports',
                    reportFiles: 'ExtentReport.html',
                    reportName: 'Selenium Extent Report'
                ])
            }
        }

        stage('7. Run Cypress User Registration E2E Test') {
            when {
                expression { return params.RUN_CYPRESS }
            }
            steps {
                dir('testing/cypress') {
                    sh '''
                        npm ci
                        npm run cy:run
                    '''
                }
            }
        }

        stage('8. Execute JMeter Performance Plans') {
            when {
                expression { return params.RUN_JMETER }
            }
            steps {
                sh '''
                    set -e
                    if ! command -v jmeter >/dev/null 2>&1; then
                      echo "JMeter not installed on Jenkins agent; skipping JMeter stage."
                      exit 0
                    fi
                    mkdir -p testing/logs testing/reports
                    rm -f testing/logs/jmeter-scenario*.jtl
                    rm -rf testing/reports/jmeter-scenario1 testing/reports/jmeter-scenario2 testing/reports/jmeter-scenario3
                    jmeter -n -t testing/jmeter/01_application_launch_load.jmx -l testing/logs/jmeter-scenario1.jtl -e -o testing/reports/jmeter-scenario1 -JHOST=127.0.0.1 -JPORT="${TEST_PORT}"
                    jmeter -n -t testing/jmeter/02_appointment_page_data_load.jmx -l testing/logs/jmeter-scenario2.jtl -e -o testing/reports/jmeter-scenario2 -JHOST=127.0.0.1 -JPORT="${TEST_PORT}"
                    jmeter -n -t testing/jmeter/03_appointment_booking_load.jmx -l testing/logs/jmeter-scenario3.jtl -e -o testing/reports/jmeter-scenario3 -JHOST=127.0.0.1 -JPORT="${TEST_PORT}" -JCSV_PATH="${WORKSPACE}/testing/jmeter/data/booking_payloads.csv"
                '''
            }
        }
    }

    post {
        always {
            sh '''
                if [ -f .ci-flask.pid ]; then
                  kill "$(cat .ci-flask.pid)" || true
                  rm -f .ci-flask.pid
                fi
                rm -rf .ci-venv
            '''
            archiveArtifacts artifacts: 'testing/reports/**,testing/screenshots/**,testing/logs/**,testing/documentation/**', allowEmptyArchive: true
        }
    }
}
