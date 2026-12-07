/* Shared UI helpers for navigation, password visibility toggles, and alerts */

(function () {
  function initNavToggle() {
    const toggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");
    if (!toggle || !navLinks) return;

    toggle.addEventListener("click", () => {
      const isOpen = navLinks.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(isOpen));
    });
  }

  function initPasswordToggles() {
    document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;

      btn.addEventListener("click", () => {
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
        btn.setAttribute("aria-pressed", String(show));

        const eyeIcon = btn.querySelector("[data-eye-open]");
        const eyeOffIcon = btn.querySelector("[data-eye-closed]");
        if (eyeIcon && eyeOffIcon) {
          eyeIcon.style.display = show ? "none" : "inline-block";
          eyeOffIcon.style.display = show ? "inline-block" : "none";
        }
      });
    });
  }

  window.VaccineUI = {
    showAlert(el, message, type) {
      if (!el) return;
      const textTarget = el.querySelector("[data-alert-text]") || el;
      textTarget.textContent = message;
      el.className = `alert visible alert-${type || "error"}`;
    },
    clearAlert(el) {
      if (!el) return;
      el.className = "alert";
    },
    createStatusBadge(status) {
      const normalized = (status || "pending").toLowerCase();
      const span = document.createElement("span");
      span.className = `status-badge status-${normalized}`;
      span.textContent = normalized;
      return span;
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    initNavToggle();
    initPasswordToggles();
  });
})();
