function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const SCAM_LABELS = {
  fake_kyc: "Fake KYC / Utility Cut",
  refund_qr_trap: "Refund QR Trap",
  collect_request_fraud: "Fake Collect Request",
  mistaken_transfer: "Mistaken Transfer",
  lottery_cashback: "Lottery / Job Scam",
  generic_scam: "Other UPI Fraud",
};

let scamChart = null;
let latestStats = null;

document.addEventListener("DOMContentLoaded", () => {
  loadDashboardStats();
  setInterval(loadDashboardStats, 20000);

  document.getElementById("refreshDashBtn")?.addEventListener("click", loadDashboardStats);
  document.getElementById("dashReportForm")?.addEventListener("submit", submitDashboardReport);

  document.getElementById("handleSearchInput")?.addEventListener("input", () => {
    if (latestStats) renderRecentHandles(latestStats.recent_handles || []);
  });

  window.AuthState.onChange((session) => {
    const banner = document.getElementById("dashAuthBanner");
    if (!banner) return;
    banner.classList.toggle("hidden", Boolean(session));
    if (!session) {
      window.AuthState.mountGoogleButton(document.getElementById("dashGoogleSlot"), "Sign in with Google");
    }
  });

  window.addEventListener("themeChanged", () => {
    if (latestStats) renderChart(latestStats.top_scam_types || []);
  });
});

async function loadDashboardStats() {
  try {
    const resp = await fetch("/api/dashboard/stats");
    if (!resp.ok) throw new Error("Failed to load stats");
    const data = await resp.json();
    latestStats = data;

    document.getElementById("statTotalScans").textContent = data.total_scans ?? 0;
    document.getElementById("statHighRisk").textContent = data.high_risk_scans ?? 0;
    document.getElementById("statTotalReports").textContent = data.total_reports ?? 0;
    document.getElementById("statUniqueHandles").textContent = data.unique_handles ?? 0;

    renderChart(data.top_scam_types || []);
    renderRecentHandles(data.recent_handles || []);

    const ts = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    document.getElementById("lastUpdatedText").textContent = `Updated ${ts}`;
  } catch {
    document.getElementById("lastUpdatedText").textContent = "Offline";
  }
}

function renderChart(items) {
  const ctx = document.getElementById("scamTypesChart");
  if (!ctx || !window.Chart) return;

  const isDark = document.documentElement.classList.contains("dark");
  const textColor = isDark ? "#a1a1aa" : "#475569";
  const gridColor = isDark ? "rgba(161, 161, 170, 0.12)" : "rgba(148, 163, 184, 0.22)";

  const labels = items.length ? items.map((i) => SCAM_LABELS[i.scam_type] || i.scam_type) : ["No reports yet"];
  const counts = items.length ? items.map((i) => i.count) : [0];

  if (scamChart) scamChart.destroy();

  scamChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Reports",
          data: counts,
          backgroundColor: ["#f43f5e", "#f97316", "#eab308", "#8b5cf6", "#0ea5e9", "#10b981"],
          borderRadius: 10,
          maxBarThickness: 46,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: textColor }, grid: { display: false } },
        y: { beginAtZero: true, ticks: { stepSize: 1, color: textColor }, grid: { color: gridColor } },
      },
    },
  });
}

function renderRecentHandles(handles) {
  const tbody = document.getElementById("recentHandlesBody");
  if (!tbody) return;

  const query = (document.getElementById("handleSearchInput")?.value || "").trim().toLowerCase();
  const filtered = query
    ? handles.filter((h) => {
        const label = (SCAM_LABELS[h.scam_type] || h.scam_type).toLowerCase();
        return h.entity_value.toLowerCase().includes(query) || label.includes(query);
      })
    : handles;

  if (!filtered.length) {
    tbody.innerHTML = `
      <tr>
        <td colspan="4" class="py-10 text-center text-sm text-slate-500 dark:text-zinc-400">
          ${query ? "No flagged handles match your filter." : "No scam handles reported yet. Submit the first community report!"}
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = filtered
    .map((h) => {
      const when = h.last_seen ? new Date(h.last_seen).toLocaleString("en-IN") : "Just now";
      const label = SCAM_LABELS[h.scam_type] || h.scam_type;
      return `
        <tr class="border-b border-slate-100 dark:border-zinc-800/80 hover:bg-slate-50 dark:hover:bg-zinc-900/60 transition-colors">
          <td class="py-3.5 px-3 font-mono text-xs sm:text-sm font-semibold text-rose-600 dark:text-rose-400 break-all">
            ${escapeHtml(h.entity_value)}
            <span class="ml-1.5 text-[10px] uppercase px-1.5 py-0.5 rounded-md bg-slate-200 dark:bg-zinc-800 text-slate-700 dark:text-zinc-300">${escapeHtml(h.entity_type)}</span>
          </td>
          <td class="py-3.5 px-3 text-xs sm:text-sm text-slate-700 dark:text-zinc-200">${escapeHtml(label)}</td>
          <td class="py-3.5 px-3 text-center">
            <span class="inline-flex items-center justify-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/20">
              ${h.report_count}
            </span>
          </td>
          <td class="py-3.5 px-3 text-xs font-mono text-slate-500 dark:text-zinc-400 whitespace-nowrap">${escapeHtml(when)}</td>
        </tr>
      `;
    })
    .join("");
}

async function submitDashboardReport(e) {
  e.preventDefault();
  const feedback = document.getElementById("dashReportFeedback");

  if (!window.AuthState.getAccessToken()) {
    feedback.className = "text-xs text-rose-600 dark:text-rose-400";
    feedback.textContent = "Sign in with Google above first.";
    return;
  }

  const amountRaw = document.getElementById("dashAmount").value.trim();
  const payload = {
    entity_type: document.getElementById("dashEntityType").value,
    entity_value: document.getElementById("dashEntityValue").value.trim(),
    scam_type: document.getElementById("dashScamType").value,
    sample_text: document.getElementById("dashSampleText").value.trim(),
    amount: amountRaw ? parseFloat(amountRaw) : null,
  };

  feedback.className = "text-xs text-slate-500";
  feedback.textContent = "Saving report...";

  try {
    const resp = await fetch("/api/reports", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...window.AuthState.getAuthHeaders() },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Failed to report");

    feedback.className = "text-xs font-semibold text-emerald-600 dark:text-emerald-400";
    feedback.textContent = `Reported '${data.data.entity_value}' (total: ${data.data.report_count}).`;
    window.Toast.show("Report published to Live Dashboard!", "success");
    e.target.reset();
    await loadDashboardStats();
  } catch (err) {
    feedback.className = "text-xs text-rose-600 dark:text-rose-400";
    feedback.textContent = err.message;
  }
}
