const authView = document.querySelector("#auth-view");
const dashboardView = document.querySelector("#dashboard-view");
const authForm = document.querySelector("#auth-form");
const authMessage = document.querySelector("#auth-message");
const fareForm = document.querySelector("#fare-form");
const fareMessage = document.querySelector("#fare-message");
const toast = document.querySelector("#toast");
const apiBase = window.GOPHERS_API_BASE || "";
let authMode = "signin";
let toastTimer;

function showMessage(element, message) {
  element.textContent = message;
}

async function request(path, options = {}) {
  if (location.protocol === "file:") {
    throw new Error("Open the Gophers server to sign in or save your fare.");
  }

  let response;
  try {
    response = await fetch(`${apiBase}${path}`, {
      ...options,
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });
  } catch {
    throw new Error("Could not reach Gophers. Check your connection and try again.");
  }

  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === "string" ? body.detail : "Something went wrong. Please try again.";
    throw new Error(detail);
  }
  return body;
}

function setBusy(button, busy, label) {
  button.disabled = busy;
  button.querySelector("span:first-child").textContent = busy ? "Please wait…" : label;
}

function setAuthMode(mode) {
  authMode = mode;
  const isSignup = mode === "signup";
  document.querySelector("#signin-tab").classList.toggle("is-active", !isSignup);
  document.querySelector("#signup-tab").classList.toggle("is-active", isSignup);
  document.querySelector("#signin-tab").setAttribute("aria-selected", String(!isSignup));
  document.querySelector("#signup-tab").setAttribute("aria-selected", String(isSignup));
  document.querySelector("#name-field").hidden = !isSignup;
  document.querySelector("#password").autocomplete = isSignup ? "new-password" : "current-password";
  document.querySelector("#auth-title").textContent = isSignup ? "Set up your account" : "Welcome back";
  document.querySelector("#auth-subtitle").textContent = isSignup
    ? "Create your driver account to set your route fare."
    : "Sign in to manage your route and fare.";
  document.querySelector("#auth-eyebrow").textContent = isSignup ? "GET STARTED" : "DRIVER ACCOUNT";
  document.querySelector("#auth-submit span:first-child").textContent = isSignup ? "Create account" : "Sign in";
  showMessage(authMessage, "");
}

function formatNaira(amount) {
  const value = Number(amount);
  return Number.isFinite(value)
    ? `₦${new Intl.NumberFormat("en-NG", { maximumFractionDigits: 0 }).format(value)}`
    : "₦—";
}

function updatePreview(route, amount) {
  document.querySelector("#preview-route").textContent = route || "Your route goes here";
  document.querySelector("#preview-amount").textContent = amount ? formatNaira(amount) : "₦—";
}

function showToast(message, isError = false) {
  window.clearTimeout(toastTimer);
  toast.textContent = message;
  toast.classList.toggle("is-error", isError);
  toast.classList.add("is-visible");
  toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 3200);
}

function renderDashboard(driver, settings) {
  authView.hidden = true;
  dashboardView.hidden = false;
  const name = driver.full_name || "Driver";
  const firstName = name.trim().split(/\s+/)[0];
  document.querySelector("#driver-name").textContent = name;
  document.querySelector("#avatar-initials").textContent = name.trim().charAt(0).toUpperCase() || "D";
  document.querySelector("#welcome-heading").textContent = `Good to have you here, ${firstName}.`;
  if (settings) {
    document.querySelector("#route-name").value = settings.route_name || "";
    document.querySelector("#fare-amount").value = settings.fare_amount || "";
    updatePreview(settings.route_name, settings.fare_amount);
    document.querySelector("#save-hint").textContent = "Your fare is up to date.";
  } else {
    updatePreview("", "");
  }
}

async function loadAccount() {
  if (location.protocol === "file:") return;

  try {
    const driver = await request("/api/auth/me");
    const settings = await request("/api/driver/settings");
    renderDashboard(driver, settings);
  } catch (error) {
    if (error.message !== "Not authenticated.") {
      showMessage(authMessage, error.message);
    }
  }
}

document.querySelector("#signin-tab").addEventListener("click", () => setAuthMode("signin"));
document.querySelector("#signup-tab").addEventListener("click", () => setAuthMode("signup"));

document.querySelector(".password-toggle").addEventListener("click", (event) => {
  const password = document.querySelector("#password");
  const visible = password.type === "password";
  password.type = visible ? "text" : "password";
  event.currentTarget.textContent = visible ? "Hide" : "Show";
  event.currentTarget.setAttribute("aria-label", visible ? "Hide password" : "Show password");
});

document.querySelectorAll(".theme-toggle").forEach((button) => {
  button.addEventListener("click", () => {
    const dark = document.documentElement.dataset.theme !== "dark";
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("gophers-theme", dark ? "dark" : "light");
    document.querySelector('meta[name="theme-color"]').content = dark ? "#121a16" : "#f6f7f2";
    document.querySelectorAll(".theme-toggle").forEach((toggle) => {
      toggle.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
    });
  });
});

const savedTheme = localStorage.getItem("gophers-theme");
const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
document.documentElement.dataset.theme = savedTheme || (prefersDark ? "dark" : "light");
document.querySelector('meta[name="theme-color"]').content =
  document.documentElement.dataset.theme === "dark" ? "#121a16" : "#f6f7f2";
document.querySelectorAll(".theme-toggle").forEach((toggle) => {
  toggle.setAttribute("aria-label", document.documentElement.dataset.theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
});

document.querySelector("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(authMessage, "");
  const submit = document.querySelector("#auth-submit");
  const email = document.querySelector("#email").value.trim();
  const password = document.querySelector("#password").value;
  const body = { email, password };
  if (authMode === "signup") body.full_name = document.querySelector("#full-name").value.trim();
  setBusy(submit, true, authMode === "signup" ? "Create account" : "Sign in");
  try {
    const driver = await request(`/api/auth/${authMode === "signup" ? "register" : "login"}`, {
      method: "POST",
      body: JSON.stringify(body),
    });
    const settings = await request("/api/driver/settings");
    renderDashboard(driver, settings);
  } catch (error) {
    showMessage(authMessage, error.message);
  } finally {
    setBusy(submit, false, authMode === "signup" ? "Create account" : "Sign in");
  }
});

document.querySelector("#fare-form").addEventListener("input", () => {
  updatePreview(document.querySelector("#route-name").value.trim(), document.querySelector("#fare-amount").value);
  document.querySelector("#save-hint").textContent = "Unsaved changes";
});

document.querySelector("#fare-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(fareMessage, "");
  const button = document.querySelector("#save-fare");
  const payload = {
    route_name: document.querySelector("#route-name").value.trim(),
    fare_amount: Number(document.querySelector("#fare-amount").value),
  };
  if (!payload.route_name || payload.route_name.length < 2) {
    showMessage(fareMessage, "Enter a route name with at least 2 characters.");
    return;
  }
  if (!Number.isInteger(payload.fare_amount) || payload.fare_amount < 1 || payload.fare_amount > 100000) {
    showMessage(fareMessage, "Enter a fare between ₦1 and ₦100,000.");
    return;
  }
  setBusy(button, true, "Save fare");
  try {
    const settings = await request("/api/driver/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    updatePreview(settings.route_name, settings.fare_amount);
    document.querySelector("#save-hint").textContent = "Your fare is up to date.";
    showToast("Your route fare has been saved.");
  } catch (error) {
    showMessage(fareMessage, error.message);
  } finally {
    setBusy(button, false, "Save fare");
  }
});

document.querySelector("#signout-button").addEventListener("click", async () => {
  try {
    await request("/api/auth/logout", { method: "POST" });
    dashboardView.hidden = true;
    authView.hidden = false;
    authForm.reset();
    setAuthMode("signin");
    showToast("You’ve signed out.");
  } catch (error) {
    showToast(error.message, true);
  }
});

if (location.protocol !== "file:" && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch((error) => {
      console.error("Could not register the offline app shell.", error);
    });
  });
}

if (location.protocol !== "file:") loadAccount();
