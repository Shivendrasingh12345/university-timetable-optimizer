/**
 * UniOptima AI — Phase 1 Authentication, RBAC Navigation & Saved Timetable History UI
 * Connects to /api/v1/auth/* and /api/v1/timetables/* using JWT Bearer tokens.
 */
(function () {
  "use strict";

  const TOKEN_KEY = "unioptima_access_token";
  const REFRESH_KEY = "unioptima_refresh_token";
  const USER_KEY = "unioptima_user";

  function getApiBase() {
    if (window.location.protocol === "file:") return "http://127.0.0.1:8000";
    return window.location.origin;
  }

  function getAccessToken() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  function getStoredUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function saveSession(accessToken, refreshToken, user) {
    if (accessToken) localStorage.setItem(TOKEN_KEY, accessToken);
    if (refreshToken) localStorage.setItem(REFRESH_KEY, refreshToken);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    renderAuthState();
  }

  function clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(USER_KEY);
    renderAuthState();
  }

  async function authFetch(path, options = {}) {
    const token = getAccessToken();
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const res = await fetch(`${getApiBase()}${path}`, Object.assign({}, options, { headers }));
    if (res.status === 401 && token) {
      clearSession();
      openLoginModal("Your session has expired. Please sign in again.");
    }
    return res;
  }

  function renderAuthState() {
    const user = getStoredUser();
    const profileBox = document.getElementById("authUserBadge");
    const loginBtn = document.getElementById("openLoginBtn");
    const logoutBtn = document.getElementById("authLogoutBtn");
    const historyBtn = document.getElementById("openSavedHistoryBtn");

    if (user) {
      if (profileBox) {
        profileBox.textContent = `${user.full_name} (${user.role.toUpperCase()})`;
        profileBox.classList.remove("hidden");
      }
      if (loginBtn) loginBtn.classList.add("hidden");
      if (logoutBtn) logoutBtn.classList.remove("hidden");
      if (historyBtn) historyBtn.classList.remove("hidden");
      applyRoleBasedNavigation(user.role);
    } else {
      if (profileBox) {
        profileBox.textContent = "";
        profileBox.classList.add("hidden");
      }
      if (loginBtn) loginBtn.classList.remove("hidden");
      if (logoutBtn) logoutBtn.classList.add("hidden");
      if (historyBtn) historyBtn.classList.add("hidden");
      applyRoleBasedNavigation("guest");
    }
  }

  function applyRoleBasedNavigation(role) {
    const datasetBtn = document.getElementById("navDatasetBtn");
    if (!datasetBtn) return;
    if (role === "student") {
      datasetBtn.classList.add("hidden");
    } else {
      datasetBtn.classList.remove("hidden");
    }
  }

  function openLoginModal(noticeText) {
    const modal = document.getElementById("authLoginModal");
    const errEl = document.getElementById("authLoginError");
    if (errEl) {
      errEl.textContent = noticeText || "";
      errEl.classList.toggle("hidden", !noticeText);
    }
    if (modal) modal.classList.remove("hidden");
  }

  function closeLoginModal() {
    const modal = document.getElementById("authLoginModal");
    if (modal) modal.classList.add("hidden");
  }

  async function handleLoginSubmit(e) {
    e.preventDefault();
    const emailEl = document.getElementById("authEmailInput");
    const passEl = document.getElementById("authPasswordInput");
    const errEl = document.getElementById("authLoginError");
    const submitBtn = document.getElementById("authLoginSubmitBtn");

    if (errEl) errEl.classList.add("hidden");
    if (submitBtn) submitBtn.disabled = true;

    try {
      const res = await fetch(`${getApiBase()}/api/v1/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: (emailEl ? emailEl.value : "").trim(),
          password: passEl ? passEl.value : "",
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Login failed.");
      }
      saveSession(data.access_token, data.refresh_token, data.user);
      closeLoginModal();
    } catch (err) {
      if (errEl) {
        errEl.textContent = err.message || "Unable to sign in.";
        errEl.classList.remove("hidden");
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  }

  async function handleLogout() {
    const refreshToken = localStorage.getItem(REFRESH_KEY);
    try {
      await authFetch("/api/v1/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      // ignore network error on logout
    }
    clearSession();
  }

  async function openSavedHistoryModal() {
    const modal = document.getElementById("savedHistoryModal");
    const tbody = document.getElementById("savedHistoryTbody");
    if (modal) modal.classList.remove("hidden");
    if (!tbody) return;
    tbody.innerHTML = '<tr><td colspan="6" class="muted-text" style="text-align:center;">Loading saved timetables...</td></tr>';

    try {
      const res = await authFetch("/api/v1/timetables?page=1&page_size=20");
      if (!res.ok) throw new Error("Could not load saved timetables.");
      const data = await res.json();
      const items = data.items || [];
      if (!items.length) {
        tbody.innerHTML = '<tr><td colspan="6" class="muted-text" style="text-align:center;">No saved timetables yet.</td></tr>';
        return;
      }
      tbody.innerHTML = items
        .map(
          (t) => `
          <tr>
            <td><strong>${escapeHtml(t.name)}</strong></td>
            <td>${escapeHtml(t.algorithm)}</td>
            <td><span class="detail-badge">${escapeHtml(t.status)}</span></td>
            <td>${Number(t.fitness_score || 0).toFixed(1)}</td>
            <td>v${t.current_version || 1}</td>
            <td>${t.created_at ? new Date(t.created_at).toLocaleString() : "-"}</td>
          </tr>`
        )
        .join("");
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" style="color:#dc2626;text-align:center;">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function init() {
    const openLoginBtn = document.getElementById("openLoginBtn");
    const closeLoginBtn = document.getElementById("closeLoginModalBtn");
    const loginForm = document.getElementById("authLoginForm");
    const logoutBtn = document.getElementById("authLogoutBtn");
    const historyBtn = document.getElementById("openSavedHistoryBtn");
    const closeHistoryBtn = document.getElementById("closeSavedHistoryBtn");

    if (openLoginBtn) openLoginBtn.addEventListener("click", () => openLoginModal(""));
    if (closeLoginBtn) closeLoginBtn.addEventListener("click", closeLoginModal);
    if (loginForm) loginForm.addEventListener("submit", handleLoginSubmit);
    if (logoutBtn) logoutBtn.addEventListener("click", handleLogout);
    if (historyBtn) historyBtn.addEventListener("click", openSavedHistoryModal);
    if (closeHistoryBtn) {
      closeHistoryBtn.addEventListener("click", () => {
        const modal = document.getElementById("savedHistoryModal");
        if (modal) modal.classList.add("hidden");
      });
    }

    renderAuthState();
  }

  window.UniOptimaAuth = {
    getAccessToken,
    getStoredUser,
    authFetch,
    openLoginModal,
    handleLogout,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
