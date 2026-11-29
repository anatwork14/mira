declare const chrome: any;

export const NATIVE_HOST_NAME = "org.mira.native_host";

export type PermissionProfile = "minimal" | "browser_guard" | "enhanced" | "proxy_guard";

export interface OriginAssessment {
  status: "connected" | "disconnected" | "unknown" | "reviewing" | "known_risk" | "rule_blocked" | "proxy_mediated" | "unsupported";
  origin: string;
  trustScore: number | null;
  trustStatus: string;
  evidenceCoverage: string;
  knowledgeRevision: number | null;
  findings: string[];
  recommendedAction: string;
}

const cache = new Map<string, { exp: number; rev: number; data: OriginAssessment }>();

export function sendNative(method: string, params: Record<string, unknown>): Promise<any> {
  return new Promise((resolve) => {
    if (typeof chrome === "undefined" || !chrome.runtime?.sendNativeMessage) {
      resolve({ ok: false, error: "Native Messaging API unavailable" });
      return;
    }
    chrome.runtime.sendNativeMessage(
      NATIVE_HOST_NAME,
      { request_id: `ext-${Date.now()}`, method, params },
      (response: any) => {
        if (chrome.runtime.lastError) {
          resolve({ ok: false, error: chrome.runtime.lastError.message });
        } else {
          resolve(response || { ok: false, error: "Empty response" });
        }
      }
    );
  });
}

export async function assessOrigin(origin: string): Promise<OriginAssessment> {
  if (!origin.startsWith("http://") && !origin.startsWith("https://")) {
    return {
      status: "unsupported",
      origin,
      trustScore: null,
      trustStatus: "UNSUPPORTED",
      evidenceCoverage: "NONE",
      knowledgeRevision: null,
      findings: [],
      recommendedAction: "Non-HTTP(S) browser schemes are outside MIRA inspection scope.",
    };
  }

  const now = Date.now();
  const cached = cache.get(origin);
  if (cached && cached.exp > now) {
    return cached.data;
  }

  const res = await sendNative("trust.assess", { scope: origin });
  if (!res?.ok) {
    return {
      status: "disconnected",
      origin,
      trustScore: null,
      trustStatus: "DISCONNECTED",
      evidenceCoverage: "NONE",
      knowledgeRevision: null,
      findings: [],
      recommendedAction: "Start MIRA Desktop / mira-daemon to enable live origin assessment.",
    };
  }

  const p = res.result?.profile || res.result || {};
  const score = typeof p.trust_score === "number" ? p.trust_score : (typeof p.trust_index === "number" ? p.trust_index : null);
  const trustStatus = String(p.status || "UNKNOWN");
  const rev = typeof p.knowledge_revision === "number" ? p.knowledge_revision : 0;
  const isRisk = trustStatus === "HIGH_CONCERN" || trustStatus === "OVERRIDDEN_MALICIOUS";

  const out: OriginAssessment = {
    status: isRisk ? "known_risk" : trustStatus === "UNKNOWN" ? "unknown" : "connected",
    origin,
    trustScore: score,
    trustStatus,
    evidenceCoverage: Array.isArray(p.evidence_ids) && p.evidence_ids.length > 0 ? "VERIFIED_EVIDENCE" : "LIMITED_OR_NONE",
    knowledgeRevision: rev,
    findings: Array.isArray(p.reasons) ? p.reasons : [],
    recommendedAction: isRisk
      ? "Review risk findings in MIRA Desktop before proceeding."
      : "No known risk recorded. Missing evidence does not guarantee safety.",
  };

  cache.set(origin, { exp: now + 30_000, rev, data: out });
  return out;
}

export interface DnrRuleSnapshot {
  schema_version: string;
  policy_revision: number;
  rule_ids: number[];
  content_hash: string;
  expires_at_epoch: number;
  rules: any[];
}

export interface BrowserGuardState {
  activeRevision: number;
  rulesConfigured: number;
  rulesInstalled: number;
  rulesApplicable: number;
  staleOrUnavailable: boolean;
  lastError: string | null;
}

const guardState: BrowserGuardState = {
  activeRevision: 0,
  rulesConfigured: 0,
  rulesInstalled: 0,
  rulesApplicable: 0,
  staleOrUnavailable: false,
  lastError: null,
};

export async function applyDnrSnapshot(snapshot: DnrRuleSnapshot, nowEpoch = Math.floor(Date.now() / 1000)): Promise<BrowserGuardState> {
  if (!snapshot || !Array.isArray(snapshot.rules)) {
    guardState.staleOrUnavailable = true;
    guardState.lastError = "INVALID_SNAPSHOT";
    return { ...guardState };
  }
  if (snapshot.policy_revision < guardState.activeRevision) {
    guardState.lastError = `ROLLBACK_REJECTED: ${snapshot.policy_revision} < ${guardState.activeRevision}`;
    return { ...guardState };
  }
  if (snapshot.expires_at_epoch <= nowEpoch) {
    guardState.staleOrUnavailable = true;
    guardState.lastError = "STALE_RULESET_EXPIRED";
    return { ...guardState };
  }

  guardState.rulesConfigured = snapshot.rules.length;
  if (typeof chrome !== "undefined" && chrome.declarativeNetRequest?.updateDynamicRules) {
    const existing = await chrome.declarativeNetRequest.getDynamicRules();
    const removeRuleIds = (existing || []).map((r: any) => r.id);
    await chrome.declarativeNetRequest.updateDynamicRules({
      removeRuleIds,
      addRules: snapshot.rules,
    });
    const reconciled = await chrome.declarativeNetRequest.getDynamicRules();
    guardState.rulesInstalled = (reconciled || []).length;
    guardState.rulesApplicable = guardState.rulesInstalled;
  } else {
    guardState.rulesInstalled = snapshot.rules.length;
    guardState.rulesApplicable = snapshot.rules.length;
  }
  guardState.activeRevision = snapshot.policy_revision;
  guardState.staleOrUnavailable = false;
  guardState.lastError = null;
  return { ...guardState };
}

export async function preflightUrl(url: string, kind: "link" | "download" = "link"): Promise<OriginAssessment> {
  const base = await assessOrigin(url);
  if (kind === "download" && base.status !== "disconnected" && base.status !== "unsupported") {
    return {
      ...base,
      recommendedAction:
        "Destination assessed. Downloaded artifact integrity and local execution remain separate and require hash verification.",
    };
  }
  return base;
}

if (typeof chrome !== "undefined" && chrome.runtime?.onMessage) {
  chrome.runtime.onMessage.addListener((msg: any, _sender: any, sendResponse: (r: any) => void) => {
    if (msg?.type === "ASSESS_ORIGIN" && typeof msg.origin === "string") {
      assessOrigin(msg.origin).then(sendResponse);
      return true;
    }
    if (msg?.type === "PREFLIGHT_URL" && typeof msg.url === "string") {
      preflightUrl(msg.url, msg.kind === "download" ? "download" : "link").then(sendResponse);
      return true;
    }
    if (msg?.type === "APPLY_DNR_SNAPSHOT" && msg.snapshot) {
      applyDnrSnapshot(msg.snapshot).then(sendResponse);
      return true;
    }
    if (msg?.type === "GET_GUARD_STATE") {
      sendResponse({ ...guardState });
      return false;
    }
    if (msg?.type === "DAEMON_STATUS") {
      sendNative("daemon.status", {}).then(sendResponse);
      return true;
    }
    return false;
  });
}
