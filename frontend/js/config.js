/**
 * Config page logic. Masked keys are never editable directly — clicking
 * "Replace" swaps the masked display for a real input + Save button, so a
 * key already on file can't be silently blanked by an empty form field.
 */

let currentConfig = null;
let pendingKeyUpdates = {}; // { locationiq_api_key: "new value" } — only set when the user actually typed a replacement
let dirty = false;

const els = {
  loading: document.getElementById("configLoading"),
  error: document.getElementById("configError"),
  errorBody: document.getElementById("configErrorBody"),
  form: document.getElementById("configForm"),
  lastSavedStrip: document.getElementById("lastSavedStrip"),

  senderName: document.getElementById("senderName"),
  businessName: document.getElementById("businessName"),
  senderAddress: document.getElementById("senderAddress"),
  unsubscribeUrl: document.getElementById("unsubscribeUrl"),
  contactEmail: document.getElementById("contactEmail"),
  outreachComplianceNote: document.getElementById("outreachComplianceNote"),

  requestDelay: document.getElementById("requestDelay"),
  followUpDays: document.getElementById("followUpDays"),

  // The four scoring-weight inputs were removed from config.html: the score
  // is built from Google's own category scores now, so there is nothing to
  // tune. No element to cache, and nothing to send.

  clearSuppressionBtn: document.getElementById("clearSuppressionBtn"),
  backupDbBtn: document.getElementById("backupDbBtn"),
  backupNote: document.getElementById("backupNote"),
  discardBtn: document.getElementById("discardBtn"),
  saveChangesBtn: document.getElementById("saveChangesBtn"),
};

const KEY_ROWS = [
  {
    key: "locationiq_api_key",
    maskedField: "locationiq_key_masked",
    configuredField: "locationiq_configured",
    pillId: "locationiqStatusPill",
    actionId: "locationiqKeyAction",
  },
  {
    key: "pagespeed_api_key",
    maskedField: "pagespeed_key_masked",
    configuredField: "pagespeed_configured",
    pillId: "pagespeedStatusPill",
    actionId: "pagespeedKeyAction",
  },
  {
    key: "hunter_api_key",
    maskedField: "hunter_key_masked",
    configuredField: "hunter_configured",
    pillId: "hunterStatusPill",
    actionId: "hunterKeyAction",
  },
  {
    key: "brave_search_api_key",
    maskedField: "brave_search_key_masked",
    configuredField: "brave_search_configured",
    pillId: "braveSearchStatusPill",
    actionId: "braveSearchKeyAction",
  },
];

function renderKeyRow(row, config) {
  const pillEl = document.getElementById(row.pillId);
  const actionEl = document.getElementById(row.actionId);
  const configured = config[row.configuredField];

  pillEl.textContent = configured ? "CONNECTED" : "NOT CONFIGURED";
  pillEl.className = `status-pill ${configured ? "connected" : "not-configured"}`;

  if (configured && !(row.key in pendingKeyUpdates)) {
    actionEl.innerHTML = `
      <span class="mono" style="color: var(--text-muted); font-size:0.8125rem;">${escapeHtml(config[row.maskedField] || "")}</span>
      <button type="button" class="btn btn-secondary replace-key-btn" data-key="${row.key}">Replace</button>
    `;
  } else {
    actionEl.innerHTML = `
      <input type="text" class="key-input" data-key="${row.key}" placeholder="Enter API key" style="flex:1;" />
      <button type="button" class="btn btn-primary save-key-btn" data-key="${row.key}">Save Key</button>
    `;
  }
}

function wireKeyRowEvents(root) {
  // Scope to one row's container when given, so re-rendering a single key row
  // never stacks a second set of listeners on the rows that still exist.
  const scope = root || document;
  scope.querySelectorAll(".replace-key-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const row = KEY_ROWS.find((r) => r.key === btn.dataset.key);
      pendingKeyUpdates[btn.dataset.key] = ""; // marks it as "in edit mode", not yet a real value
      renderKeyRow(row, currentConfig);
      wireKeyRowEvents(document.getElementById(row.actionId));
    });
  });

  scope.querySelectorAll(".key-input").forEach((input) => {
    input.addEventListener("input", () => {
      pendingKeyUpdates[input.dataset.key] = input.value;
      dirty = true;
      updateSaveBarState();
    });
  });

  scope.querySelectorAll(".save-key-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.dataset.key;
      const input = document.querySelector(`.key-input[data-key="${key}"]`);
      const value = input ? input.value.trim() : "";
      if (!value) {
        showToast("Enter a key before saving.");
        return;
      }
      try {
        currentConfig = await Api.updateConfig({ [key]: value });
        delete pendingKeyUpdates[key];
        // Re-render only this key row: renderAll() would repopulate every field
        // and clear `dirty`, silently discarding unsaved edits elsewhere.
        const row = KEY_ROWS.find((r) => r.key === key);
        renderKeyRow(row, currentConfig);
        wireKeyRowEvents(document.getElementById(row.actionId));
        if (currentConfig.updated_at) {
          els.lastSavedStrip.textContent = `Last saved: ${new Date(currentConfig.updated_at).toLocaleString()}`;
        }
        showToast("Key saved.");
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

function renderAll() {
  KEY_ROWS.forEach((row) => renderKeyRow(row, currentConfig));
  wireKeyRowEvents();

  els.senderName.value = currentConfig.sender_name || "";
  els.businessName.value = currentConfig.business_name || "";
  els.senderAddress.value = currentConfig.sender_physical_address || "";
  els.unsubscribeUrl.value = currentConfig.unsubscribe_base_url || "";
  els.contactEmail.value = currentConfig.contact_email || "";

  els.requestDelay.value = currentConfig.request_delay_seconds;
  els.followUpDays.value = currentConfig.follow_up_reminder_days;

  // The four scoring weights are no longer shown or sent. The score is now
  // built from Google's own four category scores, so there is nothing to
  // tune; the values still exist in the database but nothing reads them.
  // Sending them is deliberately skipped so a stale stored weight can never
  // look like it is still in force.

  els.lastSavedStrip.textContent = currentConfig.updated_at
    ? `Last saved: ${new Date(currentConfig.updated_at).toLocaleString()}`
    : "Not saved yet";

  dirty = false;
  updateSaveBarState();
}

function updateSaveBarState() {
  els.saveChangesBtn.textContent = dirty ? "Save Changes •" : "Save Changes";
}

[
  els.senderName,
  els.businessName,
  els.senderAddress,
  els.unsubscribeUrl,
  els.contactEmail,
  els.requestDelay,
  els.followUpDays,
].forEach((el) => {
  el.addEventListener("input", () => {
    dirty = true;
    updateSaveBarState();
  });
});

async function loadConfig() {
  els.loading.classList.remove("hidden");
  els.error.classList.add("hidden");
  els.form.classList.add("hidden");
  try {
    currentConfig = await Api.getConfig();
    renderAll();
    els.loading.classList.add("hidden");
    els.form.classList.remove("hidden");
  } catch (err) {
    els.loading.classList.add("hidden");
    els.error.classList.remove("hidden");
    els.errorBody.textContent = err.message || "Unknown error.";
  }
}

els.form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const payload = {
    sender_name: els.senderName.value.trim() || null,
    business_name: els.businessName.value.trim() || null,
    sender_physical_address: els.senderAddress.value.trim() || null,
    unsubscribe_base_url: els.unsubscribeUrl.value.trim() || null,
    contact_email: els.contactEmail.value.trim() || null,
    request_delay_seconds: parseFloat(els.requestDelay.value),
    follow_up_reminder_days: parseInt(els.followUpDays.value, 10),
  };

  // Only include a key field if the user actually typed something real into it.
  Object.entries(pendingKeyUpdates).forEach(([key, value]) => {
    if (value) payload[key] = value;
  });

  try {
    currentConfig = await Api.updateConfig(payload);
    pendingKeyUpdates = {};
    renderAll();
    showToast("Settings saved.");
  } catch (err) {
    showToast(err.message);
  }
});

els.discardBtn.addEventListener("click", () => {
  pendingKeyUpdates = {};
  loadConfig();
});

els.clearSuppressionBtn.addEventListener("click", async () => {
  if (!confirm("Clear the entire suppression list? This cannot be undone.")) return;
  showLoading(els.clearSuppressionBtn, "Clearing...");
  try {
    const res = await fetch("/api/config/suppression-list", { method: "DELETE" });
    const data = await res.json();
    showToast(`Cleared ${data.cleared} suppression entr${data.cleared === 1 ? "y" : "ies"}.`, "success");
  } catch (err) {
    showToast("Could not clear suppression list.", "error");
  } finally {
    hideLoading(els.clearSuppressionBtn);
  }
});

els.backupDbBtn.addEventListener("click", async () => {
  showLoading(els.backupDbBtn, "Backing up...");
  try {
    const res = await Api.backupDatabase();
    const kb = Math.round(res.size_bytes / 1024);
    const mb = res.size_bytes / (1024 * 1024);
    const sizeText = kb >= 1024 ? `${mb.toFixed(1)} MB` : `${kb} KB`;
    els.backupNote.textContent = `Saved ${res.file} (${sizeText}) in ${res.folder}.${
      res.older_removed ? ` Removed ${res.older_removed} older backup${res.older_removed === 1 ? "" : "s"}.` : ""
    }`;
    showToast("Database backed up.", "success");
  } catch (err) {
    els.backupNote.textContent = "Backup failed — the database was not changed.";
    showToast(err.message, "error");
  } finally {
    hideLoading(els.backupDbBtn);
  }
});

loadConfig();
