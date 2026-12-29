/* Thin fetch wrapper — every call has real error handling, no happy-path-only code. */

const API_BASE = "/api";

class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function apiRequest(path, options = {}) {
  let response;
  try {
    response = await fetch(path.startsWith("/api") ? path : `${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch (networkErr) {
    throw new ApiError("Network error — is the backend running?", 0, String(networkErr));
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch (_) {
      /* response had no JSON body */
    }
    throw new ApiError(detail, response.status, detail);
  }

  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }
  return response;
}

const Api = {
  status: () => apiRequest("/api/status"),

  listLeads: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== null && value !== undefined && value !== "") params.set(key, value);
    });
    const qs = params.toString();
    return apiRequest(`/api/leads${qs ? `?${qs}` : ""}`);
  },

  getLead: (id) => apiRequest(`/api/leads/${id}`),

  updateLead: (id, payload) =>
    apiRequest(`/api/leads/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  updateDecisionMaker: (leadId, dmId, payload) =>
    apiRequest(`/api/leads/${leadId}/decision-makers/${dmId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  suppressLead: (id) => apiRequest(`/api/leads/${id}/suppress`, { method: "POST" }),

  draftOutreach: (id) => apiRequest(`/api/leads/${id}/draft-outreach`, { method: "POST" }),

  reassessLead: (id) => apiRequest(`/api/leads/${id}/reassess`, { method: "POST" }),

	refreshAllLeads: (issueOrOptions, discoverMissing = false) => {
		const opts =
			issueOrOptions && typeof issueOrOptions === "object"
				? issueOrOptions
				: { issue: issueOrOptions, discover_missing: discoverMissing };
		const params = new URLSearchParams();
		if (opts.issue) params.set("issue", opts.issue);
		if (opts.country) params.set("country", opts.country);
		if (opts.industry) params.set("industry", opts.industry);
		if (opts.status) params.set("status", opts.status);
		if (opts.discover_missing) params.set("discover_missing", "true");
		const qs = params.toString();
		return apiRequest(`/api/leads/refresh-all${qs ? `?${qs}` : ""}`, { method: "POST" });
	},

	getRefreshProgress: () => apiRequest("/api/leads/refresh-all/progress"),

	cancelRefresh: () => apiRequest("/api/leads/refresh-all/cancel", { method: "POST" }),

  deleteLead: (id) => apiRequest(`/api/leads/${id}`, { method: "DELETE" }),

  bulkDeleteLeads: (leadIds) =>
    apiRequest(`/api/leads/bulk-delete`, { method: "POST", body: JSON.stringify({ lead_ids: leadIds }) }),

  bulkUpdateStatus: (leadIds, status) =>
    apiRequest(`/api/leads/bulk-status`, {
      method: "POST",
      body: JSON.stringify({ lead_ids: leadIds, status }),
    }),

  getDeletedLeads: () => apiRequest(`/api/leads/deleted`),

  restoreLead: (id) => apiRequest(`/api/leads/${id}/restore`, { method: "POST" }),
  restoreAllDeletedLeads: () => apiRequest(`/api/leads/restore-all`, { method: "POST" }),

  permanentlyDeleteLead: (id) => apiRequest(`/api/leads/${id}/permanent`, { method: "DELETE" }),

  getLeadActivity: (id) => apiRequest(`/api/leads/${id}/activity`),

  getRepairManifest: (id, platform = "all") => apiRequest(`/api/leads/${id}/repair-manifest?platform=${platform}`),

  discoverLeads: (payload) =>
    apiRequest("/api/leads/discover", { method: "POST", body: JSON.stringify(payload) }),

  exportUrl: (format) => `/api/leads/export?format=${format}`,

  getConfig: () => apiRequest("/api/config"),

  updateConfig: (payload) =>
    apiRequest("/api/config", { method: "PATCH", body: JSON.stringify(payload) }),

  backupDatabase: () => apiRequest("/api/config/backup", { method: "POST" }),

  listBackups: () => apiRequest("/api/config/backups"),

  getStats: () => apiRequest("/api/stats"),

  // Generic GET for any path (used for screenshot history)
  get: (path) => apiRequest(path),
};

window.Api = Api;
window.ApiError = ApiError;
