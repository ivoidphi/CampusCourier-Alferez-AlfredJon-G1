(() => {
  const root = document.documentElement;
  const themeToggle = document.querySelector("[data-theme-toggle]");
  const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");

  function applyTheme(preference) {
    const theme = preference === "system" ? (systemTheme.matches ? "dark" : "light") : preference;
    root.dataset.theme = theme;
    root.dataset.themePreference = preference;
    localStorage.setItem("campuscourier-theme", preference);

    if (themeToggle) {
      themeToggle.setAttribute("aria-label", `Theme preference: ${preference}`);
      themeToggle.title = `Theme preference: ${preference}`;
    }
  }

  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const currentPreference = root.dataset.themePreference || "system";
      const nextPreference = currentPreference === "system"
        ? (root.dataset.theme === "dark" ? "light" : "dark")
        : currentPreference === "dark" ? "light" : "system";
      applyTheme(nextPreference);
    });
  }

  systemTheme.addEventListener("change", () => {
    if (root.dataset.themePreference === "system") {
      applyTheme("system");
    }
  });

  const navToggle = document.querySelector("[data-nav-toggle]");
  const navPanel = document.querySelector("[data-nav-panel]");

  if (navToggle && navPanel) {
    navToggle.addEventListener("click", () => {
      const expanded = navToggle.getAttribute("aria-expanded") === "true";
      navToggle.setAttribute("aria-expanded", String(!expanded));
      navToggle.setAttribute("aria-label", expanded ? "Open navigation" : "Close navigation");
      navPanel.classList.toggle("is-open", !expanded);
    });
  }

  document.querySelectorAll('input[type="password"]').forEach((input) => {
    const wrapper = document.createElement("div");
    wrapper.className = "password-control";
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const toggle = document.createElement("button");
    toggle.className = "password-toggle";
    toggle.type = "button";
    toggle.textContent = "Show";
    toggle.setAttribute("aria-label", "Show password");
    toggle.setAttribute("aria-pressed", "false");
    wrapper.appendChild(toggle);

    toggle.addEventListener("click", () => {
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      toggle.textContent = showing ? "Show" : "Hide";
      toggle.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      toggle.setAttribute("aria-pressed", String(!showing));
    });
  });

  const namePlaceholders = {
    first_name: "First name",
    last_name: "Last name",
  };

  Object.entries(namePlaceholders).forEach(([name, placeholder]) => {
    const input = document.querySelector(`input[name="${name}"]`);
    if (input && !input.placeholder) {
      input.placeholder = placeholder;
    }
  });

  document.querySelectorAll('input[type="file"]').forEach((input) => {
    const fileControl = input.closest(".file-control");
    const name = fileControl ? fileControl.querySelector("[data-file-name]") : null;
    if (name) {
      input.addEventListener("change", () => {
        const selectedFile = input.files && input.files.length > 0 ? input.files[0] : null;
        name.textContent = selectedFile ? selectedFile.name : "No file selected";
      });
    }
  });

  document.querySelectorAll("[data-dismiss-alert]").forEach((button) => {
    button.addEventListener("click", () => {
      const alert = button.closest(".alert");
      if (alert) {
        alert.remove();
      }
    });
  });

  document.querySelectorAll("form").forEach((form) => {
    form.querySelectorAll(".form-group").forEach((group) => {
      const errors = group.querySelector(".errorlist");
      const field = group.querySelector("input, select, textarea");
      if (errors && field) {
        if (!errors.id) {
          errors.id = `${field.id || field.name}-errors`;
        }
        field.setAttribute("aria-invalid", "true");
        field.setAttribute("aria-describedby", errors.id);
      }
    });

    form.addEventListener("submit", () => {
      const submit = form.querySelector('button[type="submit"], input[type="submit"]');
      if (!submit || submit.disabled) {
        return;
      }

      submit.disabled = true;
      submit.setAttribute("aria-busy", "true");
      if (submit instanceof HTMLButtonElement) {
        submit.dataset.originalLabel = submit.textContent;
        submit.textContent = "Submitting…";
      }
    });
  });
})();
