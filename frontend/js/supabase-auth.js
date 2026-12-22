// Auto-switch 0.0.0.0 or 127.0.0.1 to localhost so Google OAuth never blocks local testing
if (window.location.hostname === "0.0.0.0" || window.location.hostname === "127.0.0.1") {
  window.location.replace(window.location.href.replace(window.location.hostname, "localhost"));
}

const GOOGLE_G_SVG = `
  <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
    <path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.3h6.45a5.52 5.52 0 0 1-2.39 3.62v3h3.87c2.26-2.08 3.56-5.15 3.56-8.65z"/>
    <path fill="#34A853" d="M12 24c3.24 0 5.95-1.07 7.93-2.91l-3.87-3c-1.07.72-2.45 1.15-4.06 1.15-3.12 0-5.77-2.11-6.71-4.95H1.3v3.09A12 12 0 0 0 12 24z"/>
    <path fill="#FBBC05" d="M5.29 14.29A7.2 7.2 0 0 1 4.91 12c0-.79.14-1.57.38-2.29V6.62H1.3A12 12 0 0 0 0 12c0 1.94.46 3.77 1.3 5.38l3.99-3.09z"/>
    <path fill="#EA4335" d="M12 4.75c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.3 6.62l3.99 3.09C6.23 6.86 8.88 4.75 12 4.75z"/>
  </svg>
`;

window.Toast = {
  show(message, type = "info") {
    let container = document.getElementById("toastContainer");
    if (!container) {
      container = document.createElement("div");
      container.id = "toastContainer";
      container.className = "fixed bottom-4 right-4 z-[60] flex flex-col gap-2 max-w-sm w-[calc(100%-2rem)] pointer-events-none";
      document.body.appendChild(container);
    }

    // Prevent identical stacked toasts
    const duplicate = Array.from(container.children).find(
      (item) => item.textContent.trim() === String(message).trim()
    );
    if (duplicate) return;

    const styles = {
      success: "bg-emerald-600 text-white border-emerald-500",
      error: "bg-red-600 text-white border-red-500",
      info: "bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900 border-zinc-700 dark:border-zinc-300",
    };

    const el = document.createElement("div");
    el.className = `toast-item pointer-events-auto px-4 py-3 rounded-xl text-sm font-medium shadow-xl border ${styles[type] || styles.info}`;
    el.textContent = message;
    container.appendChild(el);

    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, 3400);
  },
};

window.ThemeManager = {
  _initialized: false,
  _lastToggle: 0,

  _getButton() {
    return (
      document.getElementById("themeToggle") ||
      document.getElementById("themeToggleBtn") ||
      document.getElementById("theme-toggle") ||
      document.querySelector("[data-theme-toggle]") ||
      Array.from(document.querySelectorAll("header button, nav button")).find((b) =>
        /^(light|dark)$/i.test(b.textContent.trim())
      )
    );
  },

  getCurrent() {
    return localStorage.getItem("theme") || localStorage.getItem("upi_theme") || "dark";
  },

  apply(theme) {
    const isDark = theme === "dark";
    const root = document.documentElement;

    root.classList.toggle("dark", isDark);
    root.classList.toggle("light", !isDark);
    root.setAttribute("data-theme", theme);
    root.style.colorScheme = theme;
    localStorage.setItem("theme", theme);
    localStorage.setItem("upi_theme", theme);

    const btn = this._getButton();
    if (btn) {
      btn.innerHTML = isDark
        ? '<i data-lucide="sun" class="w-4 h-4 text-amber-400"></i><span>Light</span>'
        : '<i data-lucide="moon" class="w-4 h-4 text-slate-700"></i><span>Dark</span>';
      if (window.lucide) window.lucide.createIcons();
    }
  },

  toggle() {
    const now = Date.now();
    if (now - this._lastToggle < 150) return;
    this._lastToggle = now;
    const next = document.documentElement.classList.contains("dark") ? "light" : "dark";
    this.apply(next);
  },

  init() {
    this.apply(this.getCurrent());
    if (this._initialized) return;
    this._initialized = true;

    const btn = this._getButton();
    if (btn) {
      btn.removeAttribute("onclick");
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        this.toggle();
      });
    }
  },
};

window.AuthState = {
  _initialized: false,
  client: null,
  session: null,
  googleClientId: "",
  gsiInitialized: false,
  listeners: [],

  onChange(cb) {
    this.listeners.push(cb);
  },

  _notify() {
    this.renderAuthBar();
    this.listeners.forEach((cb) => cb(this.session));
  },

  async init() {
    if (this._initialized) return;
    this._initialized = true;

    try {
      const resp = await fetch("/api/config/public");
      if (!resp.ok) throw new Error("Failed to load public config");
      const cfg = await resp.json();
      this.googleClientId = cfg.google_client_id || "";

      if (cfg.supabase_url && cfg.supabase_publishable_key && window.supabase) {
        if (!window.__upiSupabaseClient) {
          window.__upiSupabaseClient = window.supabase.createClient(
            cfg.supabase_url,
            cfg.supabase_publishable_key
          );
        }
        this.client = window.__upiSupabaseClient;

        const { data } = await this.client.auth.getSession();
        this.session = data?.session || null;

        this.client.auth.onAuthStateChange((_event, newSession) => {
          this.session = newSession;
          this._notify();
        });
      }
    } catch (err) {
      console.warn("Supabase Auth init skipped:", err);
    }
    this._notify();
  },

  _initGsi() {
    if (this.gsiInitialized || !this.googleClientId || !window.google?.accounts?.id) return;
    window.google.accounts.id.initialize({
      client_id: this.googleClientId,
      callback: async (response) => {
        if (!this.client || !response?.credential) return;
        const { error } = await this.client.auth.signInWithIdToken({
          provider: "google",
          token: response.credential,
        });
        if (error) {
          window.Toast.show("Sign-In failed: " + error.message, "error");
        } else {
          window.Toast.show("Signed in with Google", "success");
        }
      },
    });
    this.gsiInitialized = true;
  },

  mountGoogleButton(containerEl, label = "Sign in", extraClasses = "") {
    if (!containerEl) return;

    const btnClasses =
      extraClasses ||
      "h-9 px-3.5 rounded-xl text-xs sm:text-sm font-semibold border border-slate-200 dark:border-zinc-700/90 bg-white dark:bg-zinc-900 hover:bg-slate-50 dark:hover:bg-zinc-800 text-slate-800 dark:text-zinc-100 shadow-sm transition-all";

    containerEl.innerHTML = `
      <div class="gsi-custom-shell ${btnClasses}">
        <span class="pointer-events-none inline-flex items-center gap-2 select-none">
          ${GOOGLE_G_SVG}
          <span>${label}</span>
        </span>
        <div class="gsi-overlay-layer"></div>
      </div>
    `;

    const overlay = containerEl.querySelector(".gsi-overlay-layer");
    const shell = containerEl.querySelector(".gsi-custom-shell");

    if (!this.googleClientId) {
      shell.addEventListener("click", () => this.signInFallbackOAuth());
      return;
    }

    const attachOverlay = (retries = 20) => {
      if (window.google?.accounts?.id) {
        this._initGsi();
        overlay.innerHTML = "";
        window.google.accounts.id.renderButton(overlay, {
          theme: "outline",
          size: "large",
          shape: "rectangular",
          width: 240,
        });
        return;
      }
      if (retries > 0) {
        setTimeout(() => attachOverlay(retries - 1), 200);
      } else {
        shell.addEventListener("click", () => this.signInFallbackOAuth());
      }
    };
    attachOverlay();
  },

  async signInFallbackOAuth() {
    if (!this.client) {
      window.Toast.show("Supabase Auth is not configured yet.", "error");
      return;
    }
    const redirectTo = window.location.origin + window.location.pathname;
    const { error } = await this.client.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo },
    });
    if (error) {
      window.Toast.show("Sign-In failed: " + error.message, "error");
    }
  },

  getAccessToken() {
    return this.session?.access_token || null;
  },

  getUser() {
    return this.session?.user || null;
  },

  async signOut() {
    if (!this.client) return;
    await this.client.auth.signOut();
    if (window.google?.accounts?.id) {
      window.google.accounts.id.disableAutoSelect();
    }
    this.session = null;
    this._notify();
    window.Toast.show("Signed out", "info");
  },

  getAuthHeaders() {
    const token = this.getAccessToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  },

  _getInitials(name) {
    const parts = (name || "U").trim().split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
    return parts[0].slice(0, 2).toUpperCase();
  },

  renderAuthBar() {
    const container = document.getElementById("authContainer");
    if (!container) return;

    const user = this.getUser();
    if (!user) {
      this.mountGoogleButton(container, "Sign in");
      return;
    }

    const rawName = user.user_metadata?.full_name || user.user_metadata?.name || user.email || "User";
    const safeName = rawName.replace(/[<>&"']/g, "");
    const initials = this._getInitials(safeName);
    const avatar = user.user_metadata?.avatar_url || user.user_metadata?.picture || "";

    container.innerHTML = `
      <div class="inline-flex items-center gap-2 pl-1.5 pr-1 py-1 rounded-xl border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/90 shadow-sm">
        <div class="relative w-7 h-7 rounded-lg overflow-hidden bg-gradient-to-br from-emerald-500 to-teal-600 text-white text-xs font-bold flex items-center justify-center shrink-0">
          <span>${initials}</span>
          ${
            avatar
              ? `<img src="${avatar}" alt="${safeName}" referrerpolicy="no-referrer"
                   onerror="this.style.display='none'"
                   class="absolute inset-0 w-full h-full object-cover" />`
              : ""
          }
        </div>
        <span class="hidden md:inline text-xs font-semibold text-slate-700 dark:text-zinc-200 max-w-[115px] truncate">${safeName}</span>
        <button id="signOutBtn" title="Sign out"
          class="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-medium text-slate-500 dark:text-zinc-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-slate-100 dark:hover:bg-zinc-800 transition-colors">
          <i data-lucide="log-out" class="w-3.5 h-3.5"></i>
          <span class="hidden sm:inline">Logout</span>
        </button>
      </div>
    `;
    document.getElementById("signOutBtn")?.addEventListener("click", () => this.signOut());
    if (window.lucide) window.lucide.createIcons();
  },
};

document.addEventListener("DOMContentLoaded", () => {
  window.ThemeManager.init();
  window.AuthState.init();
  if (window.lucide) window.lucide.createIcons();

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
  }
});
