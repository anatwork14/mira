export type ExperienceMode = "personal" | "developer" | "admin";
export type TimeRange = "15m" | "1h" | "24h" | "7d" | "30d";

async function tauriInvoke<T>(method: string, params: Record<string, unknown> = {}): Promise<T> {
  const tauri = (window as any).__TAURI_INTERNALS__;
  return tauri.invoke("mira_ipc_call", { method, params }) as Promise<T>;
}

async function resolveCoreUrl(): Promise<string> {
  try {
    const info = (await (window as any).__TAURI_INTERNALS__.invoke("mira_desktop_info")) as { core_url?: string };
    if (info?.core_url) {
      return info.core_url.replace(/\/$/, "");
    }
  } catch {
    // fallback to loopback core port
  }
  return "http://127.0.0.1:8088";
}

/** Low-level JSON client (WP1-owned). WP2/WP3 call it through `apiRequest` from their own data/*.ts modules. */
export async function apiRequest<T = any>(url: string, init?: RequestInit): Promise<T> { return reqJson<T>(url, init); }

async function reqJson<T>(url: string, init?: RequestInit): Promise<T> {
  let targetUrl = url;
  if (typeof window !== "undefined" && (window as any).__TAURI_INTERNALS__) {
    if (url === "/api/knowledge/health") return tauriInvoke<T>("core.health");
    if (url.startsWith("/api/software")) return tauriInvoke<T>("software.check", { q: "" });
    if (url === "/api/lab/trust-calc" && init?.body) {
      return tauriInvoke<T>("trust.passport", JSON.parse(String(init.body)));
    }
    if (url.startsWith("/api/")) {
      const base = await resolveCoreUrl();
      targetUrl = `${base}${url}`;
    }
  }
  const res = await fetch(targetUrl, init);
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${txt}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => reqJson<any>("/api/health"),
  overview: () => reqJson<any>("/api/overview"),
  settings: () => reqJson<any>("/api/settings"),
  knowledgeHealth: () => reqJson<any>("/api/knowledge/health"),
  activity: (params: Record<string, string>) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v));
    return reqJson<any>(`/api/activity?${qs.toString()}`);
  },
  eventDetail: (id: string) => reqJson<any>(`/api/events/${encodeURIComponent(id)}`),
  traces: (limit = 50) => reqJson<any>(`/api/traces?limit=${limit}`),
  traceDetail: (id: string) => reqJson<any>(`/api/traces/${encodeURIComponent(id)}`),
  logs: (params: Record<string, string>) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v));
    return reqJson<any>(`/api/logs?${qs.toString()}`);
  },
  runtimeMetrics: () => reqJson<any>("/api/metrics/runtime"),
  runtimeSupervisor: () => reqJson<any>("/api/runtime/supervisor"),
  setRuntimeProfile: (profile: string) =>
    reqJson<any>("/api/runtime/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ profile }),
    }),
  governanceApprovals: () => reqJson<any>("/api/governance/approvals"),
  toolPassports: () => reqJson<any>("/api/governance/tool-passports"),
  modelMetrics: () => reqJson<any>("/api/metrics/models"),
  retrievalMetrics: () => reqJson<any>("/api/metrics/retrieval"),
  trustProfiles: () => reqJson<any>("/api/trust"),
  softwareList: () => reqJson<any>("/api/software"),
  knowledgeGraph: (params: { node?: string; q?: string; max_nodes?: number }) => {
    const qs = new URLSearchParams();
    if (params.node) qs.set("node", params.node);
    if (params.q) qs.set("q", params.q);
    if (params.max_nodes) qs.set("max_nodes", String(params.max_nodes));
    return reqJson<any>(`/api/knowledge/graph?${qs.toString()}`);
  },
  temporalGraph: (limit = 60) => reqJson<any>(`/api/temporal/graph?limit=${limit}`),
  knowledgeSearch: (body: any) =>
    reqJson<any>(body?.mode === "adaptive" ? "/api/knowledge/adaptive" : "/api/knowledge/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body?.mode === "adaptive" ? { ...body, mode: "hybrid_graph" } : body),
    }),
  labTrustCalc: (body: { scope: string }) =>
    reqJson<any>("/api/lab/trust-calc", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  labAssess: (body: { url: string; http_method: string; direction: string; body_text: string }) =>
    reqJson<any>("/api/lab/assess", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  simulatorRun: (body: any) =>
    reqJson<any>("/api/simulator/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  inbox: () => reqJson<any>("/api/inbox"),
  inboxReview: (caseId: string, status: string) =>
    reqJson<any>(`/api/inbox/${encodeURIComponent(caseId)}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),
  decideApproval: (approvalId: string, decision: "APPROVE_ONCE" | "DENY" | "REVOKE", adminToken?: string) =>
    reqJson<any>(`/api/governance/approvals/${encodeURIComponent(approvalId)}/decide`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(adminToken ? { "X-MIRA-Admin-Token": adminToken } : {}) },
      body: JSON.stringify({ decision }),
    }),
  agents: () => reqJson<any>("/api/agents"),
  tasks: () => reqJson<any>("/api/tasks"),
  revokeTask: (taskId: string, reason: string, adminToken?: string) =>
    reqJson<any>(`/api/tasks/${encodeURIComponent(taskId)}/revoke`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(adminToken ? { "X-MIRA-Admin-Token": adminToken } : {}),
      },
      body: JSON.stringify({ reason }),
    }),
  knowledgeSources: () => reqJson<any>("/api/knowledge/sources"),
  knowledgePacks: () => reqJson<any>("/api/knowledge/packs"),
  revokePack: (packId: string, version: string | null, reason: string, adminToken?: string) =>
    reqJson<any>("/api/knowledge/packs/revoke", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(adminToken ? { "X-MIRA-Admin-Token": adminToken } : {}),
      },
      body: JSON.stringify({ pack_id: packId, version, reason }),
    }),
  exposures: () => reqJson<any>("/api/knowledge/exposures"),
  feedback: () => reqJson<any>("/api/feedback"),
  submitFeedback: (body: any) =>
    reqJson<any>("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  enterpriseOverview: () => reqJson<any>("/api/enterprise/overview"),
};
