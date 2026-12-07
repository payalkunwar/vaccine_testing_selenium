const { defineConfig } = require("cypress");
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

let managedServerProcess = null;

function resolvePythonExecutable() {
  const repoVenvPython = path.resolve(__dirname, "..", "..", "venv", "bin", "python");
  if (fs.existsSync(repoVenvPython)) {
    return repoVenvPython;
  }
  return process.env.PYTHON_BIN || "python3";
}

function stopManagedServer() {
  if (managedServerProcess && !managedServerProcess.killed) {
    try {
      managedServerProcess.kill("SIGTERM");
    } catch (_err) {
      // Ignore already-exited child
    }
    managedServerProcess = null;
  }
}

async function verifyIsolatedHealth(baseUrl, expectedDb) {
  const healthUrl = `${baseUrl.replace(/\/$/, "")}/api/health`;
  const resp = await fetch(healthUrl);
  if (!resp.ok) {
    throw new Error(`Health check failed at ${healthUrl} with HTTP ${resp.status}`);
  }
  const body = await resp.json();
  if (body.database !== "connected") {
    throw new Error(`MongoDB is not connected at ${healthUrl}: ${JSON.stringify(body)}`);
  }
  if (!body.databaseName || body.databaseName.toLowerCase() === "vaccine") {
    throw new Error(
      `SAFETY ABORT: Cypress target ${baseUrl} is connected to production database '${body.databaseName || "<unknown>"}'. ` +
        `Expected '${expectedDb}'. Start Flask with MONGO_DB_NAME=${expectedDb} or let Cypress launch the isolated server.`
    );
  }
  if (body.databaseName !== expectedDb) {
    throw new Error(
      `Database isolation mismatch at ${baseUrl}: expected '${expectedDb}', got '${body.databaseName}'.`
    );
  }
  return body;
}

function startIsolatedTestServer(expectedDb) {
  return new Promise((resolve, reject) => {
    const pythonBin = resolvePythonExecutable();
    const scriptPath = path.resolve(__dirname, "..", "scripts", "run_with_test_server.py");
    const env = {
      ...process.env,
      MONGO_DB_NAME: expectedDb,
      FLASK_DEBUG: "false",
    };

    const child = spawn(pythonBin, [scriptPath, "--server-only"], {
      cwd: path.resolve(__dirname, "..", ".."),
      env,
      stdio: ["pipe", "pipe", "pipe"],
    });
    managedServerProcess = child;

    let stdoutBuffer = "";
    let stderrBuffer = "";
    let settled = false;

    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        stopManagedServer();
        reject(new Error(`Timed out waiting for isolated Flask server. stderr: ${stderrBuffer}`));
      }
    }, 15000);

    child.stdout.on("data", (chunk) => {
      stdoutBuffer += chunk.toString();
      const match = stdoutBuffer.match(/QA_SERVER_READY\s+(https?:\/\/[^\s]+)/);
      if (match && !settled) {
        settled = true;
        clearTimeout(timer);
        resolve(match[1].trim());
      }
    });

    child.stderr.on("data", (chunk) => {
      stderrBuffer += chunk.toString();
    });

    child.on("exit", (code) => {
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        reject(new Error(`Isolated Flask server exited early (code ${code}). stderr: ${stderrBuffer}`));
      }
    });
  });
}

module.exports = defineConfig({
  e2e: {
    specPattern: "e2e/**/*.cy.js",
    supportFile: false,
    screenshotsFolder: "../screenshots/cypress",
    videosFolder: "../reports/cypress-videos",
    video: false,
    defaultCommandTimeout: 8000,
    async setupNodeEvents(on, config) {
      const expectedDb = (process.env.MONGO_DB_NAME || "vaccine_test").trim();
      if (expectedDb.toLowerCase() === "vaccine" || !expectedDb) {
        throw new Error("SAFETY ABORT: MONGO_DB_NAME for Cypress must never be 'vaccine'.");
      }

      if (process.env.CYPRESS_BASE_URL) {
        const targetUrl = process.env.CYPRESS_BASE_URL.trim();
        await verifyIsolatedHealth(targetUrl, expectedDb);
        config.baseUrl = targetUrl;
      } else {
        const isolatedUrl = await startIsolatedTestServer(expectedDb);
        await verifyIsolatedHealth(isolatedUrl, expectedDb);
        config.baseUrl = isolatedUrl;
      }

      if (config.isTextTerminal) {
        on("after:run", () => {
          stopManagedServer();
        });
      }
      process.on("exit", stopManagedServer);
      process.on("SIGINT", () => {
        stopManagedServer();
        process.exit(130);
      });
      process.on("SIGTERM", () => {
        stopManagedServer();
        process.exit(143);
      });

      return config;
    },
  },
});
