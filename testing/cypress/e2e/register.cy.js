describe("STQA Cypress Scenario - User Registration E2E", () => {
  before(() => {
    // Safety guard: abort immediately if Flask is connected to the production `vaccine` database
    cy.request("/api/health").then((resp) => {
      expect(resp.status).to.eq(200);
      expect(resp.body.database).to.eq("connected");
      expect(resp.body.databaseName, "Must never run Cypress against production 'vaccine' DB").to.not.eq("vaccine");
      expect(resp.body.databaseName).to.eq("vaccine_test");
    });
  });

  it("CY_01A: Prevents empty required-field registration submissions", () => {
    cy.visit("/register");
    cy.get("h1.auth-title").should("contain.text", "Create Patient Account");
    cy.get("#registerForm").should("be.visible");

    // 1. Submit completely empty form
    cy.get("#registerBtn").click();
    cy.get("#registerAlert")
      .should("be.visible")
      .and("contain.text", "Full name must be at least 2 characters.");
    cy.url().should("include", "/register");

    // 2. Fill full name, leave email and passwords empty
    cy.get("#fullName").clear().type("Validation Check User");
    cy.get("#registerBtn").click();
    cy.get("#registerAlert")
      .should("be.visible")
      .and("contain.text", "Please enter a valid email address.");
    cy.url().should("include", "/register");

    // 3. Fill email, leave password and confirm password empty
    cy.get("#email").clear().type("validation.check@test.local");
    cy.get("#registerBtn").click();
    cy.get("#registerAlert")
      .should("be.visible")
      .and("contain.text", "Password must be at least 8 characters.");
    cy.url().should("include", "/register");

    cy.screenshot("CY_01_Register_Empty_Validation");
  });

  it("CY_01B: Registers a new unique user and redirects to Patient Dashboard", () => {
    const uniqueSuffix = `${Date.now()}_${Math.floor(Math.random() * 100000)}`;
    const fullName = `Cypress Patient ${uniqueSuffix}`;
    const uniqueEmail = `cypress.reg.${uniqueSuffix}@test.local`;
    const runtimePassword = `CypressPass#${uniqueSuffix}!`;

    cy.visit("/register");
    cy.get("h1.auth-title").should("contain.text", "Create Patient Account");

    // Fill actual registration form fields
    cy.get("#fullName").clear().type(fullName);
    cy.get("#email").clear().type(uniqueEmail);
    cy.get("#password").clear().type(runtimePassword, { log: false });
    cy.get("#confirmPassword").clear().type(runtimePassword, { log: false });

    cy.intercept("POST", "/api/auth/register").as("registerRequest");
    cy.get("#registerBtn").click();

    // Verify backend registration response (201 Created)
    cy.wait("@registerRequest").then((interception) => {
      expect(interception.response.statusCode).to.eq(201);
      expect(interception.response.body.status).to.eq("success");
      expect(interception.response.body.user.email).to.eq(uniqueEmail.toLowerCase());
      expect(interception.response.body.user.fullName).to.eq(fullName);
      expect(interception.response.body.user.role).to.eq("user");
      expect(interception.response.body.user.userId).to.be.a("string").and.not.be.empty;
    });

    // Verify redirect to /dashboard and authenticated session state
    cy.url().should("include", "/dashboard");
    cy.get("#userFullName").should("contain.text", fullName);
    cy.get("#userEmail").should("contain.text", uniqueEmail.toLowerCase());
    cy.get("#userId").should("not.be.empty");
    cy.get("#newBookingBtn").should("be.visible");

    cy.request("/api/auth/me").then((meResp) => {
      expect(meResp.status).to.eq(200);
      expect(meResp.body.user.email).to.eq(uniqueEmail.toLowerCase());
    });

    cy.screenshot("CY_01_Register_Dashboard_Success");
  });
});
