function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const DEMO_PRESETS = {
  meena:
    "URGENT: Your electricity will be cut tonight at 9:30 PM due to unpaid bill. Approve collect request from SBI-KYC-Update (sbi-kyc-update@ybl) or scan QR to receive refund immediately.",
  mistaken:
    "Bhaiya galti se aapke number par Rs 5000 UPI ho gaya hai. Mera beta hospital mein hai, please turant 9988776655@ybl par wapas bhej do.",
  safe:
    "Dear Customer, Rs 180.00 debited from A/c XX4821 on 19-Dec-26 to VPA canteen.vit@oksbi. UPI Ref No 635412890123. Available bal Rs 8,420.00.",
};

const GAUGE_CIRCUMFERENCE = 2 * Math.PI * 42; // 263.89

let lastScanResult = null;
let lastUploadedFile = null;
let lastContextText = "";

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initTextHelpers();
  initPresets();
  initDropzone("qrDropZone", "inputQrFile", "qrPreviewWrap", "qrPreview", "qrFileName", "clearQrBtn");
  initDropzone("screenshotDropZone", "inputScreenshotFile", "screenshotPreviewWrap", "screenshotPreview", "screenshotFileName", "clearScreenshotBtn");
  initForms();
  initVoiceControls();
  initModals();
  initCopyAlert();

  window.AuthState.onChange((session) => {
    const warn = document.getElementById("reportAuthWarning");
    if (warn) warn.classList.toggle("hidden", Boolean(session));
  });
});

function initTabs() {
  const buttons = document.querySelectorAll(".scan-tab-btn");
  const panels = {
    text: document.getElementById("panel-text"),
    qr: document.getElementById("panel-qr"),
    screenshot: document.getElementById("panel-screenshot"),
    upi: document.getElementById("panel-upi"),
  };

  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      buttons.forEach((b) => b.classList.remove("tab-active"));
      btn.classList.add("tab-active");

      Object.entries(panels).forEach(([key, el]) => {
        if (el) el.classList.toggle("hidden", key !== target);
      });
      hideError();
    });
  });
}

function initTextHelpers() {
  const textarea = document.getElementById("inputText");
  const charCount = document.getElementById("charCount");
  const clearBtn = document.getElementById("clearTextBtn");

  const updateMeta = () => {
    const len = textarea.value.length;
    if (charCount) charCount.textContent = `${len} chars`;
    if (clearBtn) clearBtn.classList.toggle("hidden", len === 0);
  };

  textarea?.addEventListener("input", updateMeta);
  textarea?.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      document.getElementById("formText")?.requestSubmit();
    }
  });

  clearBtn?.addEventListener("click", () => {
    textarea.value = "";
    updateMeta();
    textarea.focus();
  });
}

function initPresets() {
  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.preset;
      const textarea = document.getElementById("inputText");
      if (textarea && DEMO_PRESETS[key]) {
        textarea.value = DEMO_PRESETS[key];
        textarea.dispatchEvent(new Event("input"));
        textarea.focus();
      }
    });
  });
}

function initDropzone(zoneId, inputId, wrapId, previewId, nameId, clearBtnId) {
  const zone = document.getElementById(zoneId);
  const input = document.getElementById(inputId);
  const wrap = document.getElementById(wrapId);
  const preview = document.getElementById(previewId);
  const fileName = document.getElementById(nameId);
  const clearBtn = document.getElementById(clearBtnId);

  if (!zone || !input) return;

  const renderFile = (file) => {
    if (!file) {
      wrap?.classList.add("hidden");
      return;
    }
    if (fileName) fileName.textContent = file.name;
    const reader = new FileReader();
    reader.onload = (e) => {
      if (preview) preview.src = e.target.result;
      wrap?.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  };

  input.addEventListener("change", () => renderFile(input.files?.[0]));

  ["dragenter", "dragover"].forEach((evt) => {
    zone.addEventListener(evt, (e) => {
      e.preventDefault();
      zone.classList.add("dropzone-active");
    });
  });

  ["dragleave", "drop"].forEach((evt) => {
    zone.addEventListener(evt, (e) => {
      e.preventDefault();
      zone.classList.remove("dropzone-active");
    });
  });

  zone.addEventListener("drop", (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (file) {
      const dt = new DataTransfer();
      dt.items.add(file);
      input.files = dt.files;
      renderFile(file);
    }
  });

  clearBtn?.addEventListener("click", () => {
    input.value = "";
    wrap?.classList.add("hidden");
  });
}

function initVoiceControls() {
  const voiceBtn = document.getElementById("voiceInputBtn");
  const textarea = document.getElementById("inputText");
  const statusEl = document.getElementById("voiceStatus");

  voiceBtn?.addEventListener("click", () => {
    window.VoiceShield.toggleVoiceInput(textarea, voiceBtn, statusEl);
  });

  document.getElementById("speakEnBtn")?.addEventListener("click", () => {
    if (!lastScanResult) return;
    const msg = `${lastScanResult.scam_label}. Risk score ${lastScanResult.risk_score} out of 100. ${lastScanResult.en_action} ${lastScanResult.en_explanation}`;
    window.VoiceShield.speak(msg, "en-IN");
  });

  document.getElementById("speakHiBtn")?.addEventListener("click", () => {
    if (!lastScanResult) return;
    const msg = `खतरा स्कोर 100 में से ${lastScanResult.risk_score} है। ${lastScanResult.hi_action} ${lastScanResult.hi_explanation}`;
    window.VoiceShield.speak(msg, "hi-IN");
  });

  document.getElementById("stopSpeakBtn")?.addEventListener("click", () => {
    window.VoiceShield.stopSpeaking();
  });
}

function initCopyAlert() {
  document.getElementById("copyAlertBtn")?.addEventListener("click", async () => {
    if (!lastScanResult) return;
    const summary =
      `UPI Scam Shield Alert (${lastScanResult.risk_score}/100 — ${lastScanResult.scam_label})\n` +
      `EN: ${lastScanResult.en_action}\n` +
      `HI: ${lastScanResult.hi_action}`;
    try {
      await navigator.clipboard.writeText(summary);
      window.Toast.show("Warning copied—paste into WhatsApp to alert family!", "success");
    } catch {
      window.Toast.show("Could not copy automatically.", "error");
    }
  });
}

function initForms() {
  document.getElementById("formText")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = document.getElementById("inputText").value.trim();
    if (!text) return showError("Please paste an SMS or WhatsApp message first.");

    lastUploadedFile = null;
    lastContextText = text;
    await executeScan("/api/scan/text", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...window.AuthState.getAuthHeaders() },
      body: JSON.stringify({ text }),
    });
  });

  document.getElementById("formQr")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = document.getElementById("inputQrFile").files?.[0];
    const contextText = document.getElementById("inputQrContext").value.trim();
    if (!file) return showError("Please upload a QR code image first.");

    lastUploadedFile = file;
    lastContextText = contextText;

    const fd = new FormData();
    fd.append("file", file);
    fd.append("context_text", contextText);

    await executeScan("/api/scan/qr", {
      method: "POST",
      headers: { ...window.AuthState.getAuthHeaders() },
      body: fd,
    });
  });

  document.getElementById("formScreenshot")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = document.getElementById("inputScreenshotFile").files?.[0];
    const contextText = document.getElementById("inputScreenshotContext").value.trim();
    if (!file) return showError("Please upload a screenshot first.");

    lastUploadedFile = file;
    lastContextText = contextText;

    const fd = new FormData();
    fd.append("file", file);
    fd.append("context_text", contextText);

    await executeScan("/api/scan/screenshot", {
      method: "POST",
      headers: { ...window.AuthState.getAuthHeaders() },
      body: fd,
    });
  });

  document.getElementById("formUpi")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const upi_id = document.getElementById("inputUpiId").value.trim();
    const payee_name = document.getElementById("inputPayeeName").value.trim();
    const amountRaw = document.getElementById("inputAmount").value.trim();
    const note = document.getElementById("inputUpiNote").value.trim();

    if (!upi_id) return showError("Please enter a UPI ID (e.g. sbi-kyc-update@ybl).");

    lastUploadedFile = null;
    lastContextText = `${upi_id} ${payee_name} ${note}`.trim();

    await executeScan("/api/scan/upi", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...window.AuthState.getAuthHeaders() },
      body: JSON.stringify({
        upi_id,
        payee_name,
        amount: amountRaw ? parseFloat(amountRaw) : null,
        note,
      }),
    });
  });

  document.getElementById("runDeepAiBtn")?.addEventListener("click", runDeepAIAnalysis);
}

async function executeScan(url, options) {
  hideError();
  setLoading(true);
  window.VoiceShield.stopSpeaking();

  try {
    const resp = await fetch(url, options);
    const data = await resp.json();

    if (!resp.ok) {
      showError(data.detail || "Scan failed. Please check your input and try again.");
      return;
    }

    lastScanResult = data;
    renderResult(data);
  } catch {
    showError("Cannot reach the scanner server. Make sure FastAPI is running on localhost:8000.");
  } finally {
    setLoading(false);
  }
}

function renderResult(data) {
  const section = document.getElementById("resultSection");
  section.classList.remove("hidden");

  const deepBox = document.getElementById("deepAiResultBox");
  deepBox.classList.add("hidden");
  deepBox.innerHTML = "";
  document.getElementById("deepAiLoader").classList.add("hidden");

  const badge = document.getElementById("riskBadge");
  const gauge = document.getElementById("riskGaugeCircle");
  const actionBanner = document.getElementById("actionBanner");

  if (data.risk_level === "HIGH_RISK") {
    badge.className = "inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/30";
    badge.textContent = "High Risk — Likely Scam";
    gauge.setAttribute("class", "gauge-ring stroke-rose-500");
    actionBanner.className = "rounded-2xl p-4 sm:p-5 border border-rose-500/40 bg-rose-500/10 space-y-3.5";
  } else if (data.risk_level === "CAUTION") {
    badge.className = "inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30";
    badge.textContent = "Caution — Verify First";
    gauge.setAttribute("class", "gauge-ring stroke-amber-500");
    actionBanner.className = "rounded-2xl p-4 sm:p-5 border border-amber-500/40 bg-amber-500/10 space-y-3.5";
  } else {
    badge.className = "inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30";
    badge.textContent = "Looks Safe";
    gauge.setAttribute("class", "gauge-ring stroke-emerald-500");
    actionBanner.className = "rounded-2xl p-4 sm:p-5 border border-emerald-500/40 bg-emerald-500/10 space-y-3.5";
  }

  // Animate radial SVG gauge
  const offset = GAUGE_CIRCUMFERENCE * (1 - Math.min(100, Math.max(0, data.risk_score)) / 100);
  gauge.style.strokeDashoffset = String(offset);

  document.getElementById("riskScoreNum").textContent = `${data.risk_score}`;
  document.getElementById("scamLabel").textContent = data.scam_label;
  document.getElementById("latencyBadge").textContent = `${data.latency_ms} ms`;
  document.getElementById("cacheBadge").textContent = data.cached ? "Redis Cache Hit" : "Live Hybrid Scan";

  // Breakdown bars
  document.getElementById("ruleScoreVal").textContent = `${data.rule_score}/100`;
  document.getElementById("ruleScoreBar").style.width = `${data.rule_score}%`;
  document.getElementById("mlScoreVal").textContent = `${data.ml_score}/100`;
  document.getElementById("mlScoreBar").style.width = `${data.ml_score}%`;
  document.getElementById("communityBoostVal").textContent = `+${data.community_boost}`;
  document.getElementById("communityBoostBar").style.width = `${Math.min(100, data.community_boost * 2)}%`;

  // Bilingual verdict
  document.getElementById("enActionText").textContent = data.en_action;
  document.getElementById("hiActionText").textContent = data.hi_action;
  document.getElementById("enExplanationText").textContent = data.en_explanation;
  document.getElementById("hiExplanationText").textContent = data.hi_explanation;

  // Decoded QR Details
  const qrBox = document.getElementById("qrDecodedBox");
  const qrContent = document.getElementById("qrDecodedContent");
  if (data.qr_details && data.qr_details.found) {
    qrBox.classList.remove("hidden");
    const q = data.qr_details;
    qrContent.innerHTML = `
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs sm:text-sm">
        <div><span class="text-slate-500 dark:text-zinc-400">Direction:</span> <span class="${q.is_upi_pay ? "text-rose-600 dark:text-rose-400 font-bold" : "font-semibold"}">${escapeHtml(q.direction)}</span></div>
        <div><span class="text-slate-500 dark:text-zinc-400">Payee UPI:</span> <code class="font-mono font-semibold">${escapeHtml(q.pa || "None")}</code></div>
        <div><span class="text-slate-500 dark:text-zinc-400">Payee Name:</span> <span class="font-medium">${escapeHtml(q.pn || "None")}</span></div>
        <div><span class="text-slate-500 dark:text-zinc-400">Amount:</span> <span class="font-semibold">${q.am ? "₹" + escapeHtml(q.am) : "User-entered"}</span></div>
      </div>
    `;
  } else {
    qrBox.classList.add("hidden");
  }

  // Red Flags
  const flagsEl = document.getElementById("redFlagsList");
  if (data.red_flags && data.red_flags.length > 0) {
    flagsEl.innerHTML = data.red_flags
      .map((f) => {
        const pillColor =
          f.severity === "high"
            ? "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/25"
            : f.severity === "medium"
            ? "bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/25"
            : "bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/25";
        return `
          <li class="p-3.5 rounded-2xl bg-slate-50 dark:bg-zinc-900/70 border border-slate-200/80 dark:border-zinc-800 flex flex-col sm:flex-row sm:items-start gap-2.5">
            <span class="shrink-0 px-2.5 py-0.5 rounded-lg text-[11px] font-mono font-semibold border ${pillColor}">${escapeHtml(f.code)}</span>
            <span class="text-xs sm:text-sm text-slate-700 dark:text-zinc-200 leading-relaxed">${escapeHtml(f.detail)}</span>
          </li>
        `;
      })
      .join("");
  } else {
    flagsEl.innerHTML = `<li class="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 text-xs sm:text-sm font-medium text-emerald-700 dark:text-emerald-300">No deterministic fraud red flags were triggered.</li>`;
  }

  // ML Triggers
  const mlBox = document.getElementById("mlTriggersBox");
  const mlList = document.getElementById("mlTriggersList");
  if (data.ml_triggers && data.ml_triggers.length > 0) {
    mlBox.classList.remove("hidden");
    mlList.innerHTML = data.ml_triggers
      .map(
        (word) =>
          `<span class="px-2.5 py-1 rounded-lg text-xs font-mono font-medium bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border border-indigo-500/20">${escapeHtml(word)}</span>`
      )
      .join("");
  } else {
    mlBox.classList.add("hidden");
  }

  if (window.lucide) window.lucide.createIcons();
  section.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function runDeepAIAnalysis() {
  if (!lastScanResult) return;

  const btn = document.getElementById("runDeepAiBtn");
  const loader = document.getElementById("deepAiLoader");
  const resultBox = document.getElementById("deepAiResultBox");

  btn.disabled = true;
  loader.classList.remove("hidden");
  resultBox.classList.add("hidden");

  try {
    let resp;
    if (lastUploadedFile && (lastScanResult.input_type === "screenshot" || lastScanResult.input_type === "qr")) {
      const fd = new FormData();
      fd.append("file", lastUploadedFile);
      fd.append("context_text", lastScanResult.extracted_text || lastContextText || "");
      fd.append("rule_score", String(lastScanResult.rule_score));
      fd.append("ml_score", String(lastScanResult.ml_score));

      resp = await fetch("/api/scan/deep-ai/image", {
        method: "POST",
        headers: { ...window.AuthState.getAuthHeaders() },
        body: fd,
      });
    } else {
      resp = await fetch("/api/scan/deep-ai/text", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...window.AuthState.getAuthHeaders() },
        body: JSON.stringify({
          text: lastScanResult.extracted_text || lastContextText || "Analyze UPI details",
          upi_id: lastScanResult.extracted_upi_ids?.[0] || "",
          rule_score: lastScanResult.rule_score,
          ml_score: lastScanResult.ml_score,
        }),
      });
    }

    const ai = await resp.json();
    if (!resp.ok) throw new Error(ai.detail || "Gemini analysis failed");

    const tacticsHtml = (ai.tactics_detected || [])
      .map(
        (t) =>
          `<span class="px-2.5 py-1 rounded-lg text-xs font-medium bg-violet-500/15 text-violet-800 dark:text-violet-200 border border-violet-500/20">${escapeHtml(t)}</span>`
      )
      .join("");

    resultBox.innerHTML = `
      <div class="space-y-3 pt-1">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-bold uppercase tracking-wider text-violet-700 dark:text-violet-300">Assessment: ${escapeHtml(ai.ai_risk_assessment)}</span>
          <span class="text-xs text-slate-500 dark:text-zinc-400">${escapeHtml(ai.confidence_note)}</span>
        </div>
        <div class="flex flex-wrap gap-1.5">${tacticsHtml}</div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs sm:text-sm">
          <div class="p-3.5 rounded-xl bg-white dark:bg-zinc-900/90 border border-violet-500/20 space-y-1.5">
            <p class="font-bold text-slate-800 dark:text-zinc-100">English Summary</p>
            <p class="text-slate-600 dark:text-zinc-300 leading-relaxed">${escapeHtml(ai.en_simple_summary)}</p>
            <p class="font-semibold text-violet-700 dark:text-violet-300 pt-1">Action: ${escapeHtml(ai.one_clear_action_en)}</p>
          </div>
          <div class="p-3.5 rounded-xl bg-white dark:bg-zinc-900/90 border border-violet-500/20 space-y-1.5">
            <p class="font-bold text-slate-800 dark:text-zinc-100">हिंदी सारांश</p>
            <p class="text-slate-600 dark:text-zinc-300 leading-relaxed">${escapeHtml(ai.hi_simple_summary)}</p>
            <p class="font-semibold text-violet-700 dark:text-violet-300 pt-1">क्या करें: ${escapeHtml(ai.one_clear_action_hi)}</p>
          </div>
        </div>
      </div>
    `;
    resultBox.classList.remove("hidden");
  } catch (err) {
    resultBox.innerHTML = `<p class="text-xs sm:text-sm text-rose-600 dark:text-rose-400">Deep AI Error: ${escapeHtml(err.message)}</p>`;
    resultBox.classList.remove("hidden");
  } finally {
    loader.classList.add("hidden");
    btn.disabled = false;
  }
}

function initModals() {
  const reportModal = document.getElementById("reportModal");
  const fpModal = document.getElementById("fpModal");

  document.getElementById("openReportBtn")?.addEventListener("click", () => {
    const authWarn = document.getElementById("reportAuthWarning");
    const isLoggedIn = Boolean(window.AuthState.getUser());
    authWarn.classList.toggle("hidden", isLoggedIn);
    if (!isLoggedIn) {
      window.AuthState.mountGoogleButton(document.getElementById("reportGoogleSlot"), "Sign in with Google");
    }
    document.getElementById("reportFeedback").textContent = "";

    if (lastScanResult) {
      const detectedUpi = lastScanResult.extracted_upi_ids?.[0] || lastScanResult.qr_details?.pa || "";
      document.getElementById("reportEntityValue").value = detectedUpi;
      document.getElementById("reportSampleText").value = (lastScanResult.extracted_text || lastContextText || "").slice(0, 500);
      const validTypes = ["fake_kyc", "refund_qr_trap", "collect_request_fraud", "mistaken_transfer", "lottery_cashback", "generic_scam"];
      if (validTypes.includes(lastScanResult.scam_type)) {
        document.getElementById("reportScamType").value = lastScanResult.scam_type;
      }
    }
    reportModal.classList.remove("hidden");
  });

  document.getElementById("closeReportModal")?.addEventListener("click", () => reportModal.classList.add("hidden"));

  document.getElementById("reportForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const feedback = document.getElementById("reportFeedback");

    if (!window.AuthState.getAccessToken()) {
      feedback.className = "text-xs text-rose-600 dark:text-rose-400";
      feedback.textContent = "Please sign in with Google above first.";
      return;
    }

    const amountRaw = document.getElementById("reportAmount").value.trim();
    const payload = {
      entity_type: document.getElementById("reportEntityType").value,
      entity_value: document.getElementById("reportEntityValue").value.trim(),
      scam_type: document.getElementById("reportScamType").value,
      sample_text: document.getElementById("reportSampleText").value.trim(),
      amount: amountRaw ? parseFloat(amountRaw) : null,
    };

    feedback.className = "text-xs text-slate-500";
    feedback.textContent = "Publishing to Supabase & Redis live feed...";

    try {
      const resp = await fetch("/api/reports", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...window.AuthState.getAuthHeaders() },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Could not submit report");

      feedback.className = "text-xs font-semibold text-emerald-600 dark:text-emerald-400";
      feedback.textContent = `Reported! '${data.data.entity_value}' now has ${data.data.report_count} report(s).`;
      window.Toast.show(`Flagged ${data.data.entity_value} on Live Shield`, "success");
    } catch (err) {
      feedback.className = "text-xs text-rose-600 dark:text-rose-400";
      feedback.textContent = err.message;
    }
  });

  document.getElementById("openFpBtn")?.addEventListener("click", () => {
    document.getElementById("fpFeedback").textContent = "";
    document.getElementById("fpNote").value = "";
    fpModal.classList.remove("hidden");
  });

  document.getElementById("closeFpModal")?.addEventListener("click", () => fpModal.classList.add("hidden"));

  document.getElementById("fpForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const feedback = document.getElementById("fpFeedback");
    const user_note = document.getElementById("fpNote").value.trim();

    try {
      const resp = await fetch("/api/review/false-positive", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...window.AuthState.getAuthHeaders() },
        body: JSON.stringify({
          scan_log_id: lastScanResult?.scan_log_id || null,
          user_note,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Failed to submit review");

      feedback.className = "text-xs font-semibold text-emerald-600 dark:text-emerald-400";
      feedback.textContent = `Queued for false-positive review (#${data.review_id}).`;
      window.Toast.show("Review submitted. Thank you!", "success");
    } catch (err) {
      feedback.className = "text-xs text-rose-600 dark:text-rose-400";
      feedback.textContent = err.message;
    }
  });
}

function setLoading(isLoading) {
  document.getElementById("scanLoader")?.classList.toggle("hidden", !isLoading);
}

function showError(msg) {
  const box = document.getElementById("scanError");
  const text = document.getElementById("scanErrorText");
  if (box && text) {
    text.textContent = msg;
    box.classList.remove("hidden");
  }
}

function hideError() {
  document.getElementById("scanError")?.classList.add("hidden");
}
