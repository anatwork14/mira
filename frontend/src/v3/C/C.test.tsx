// @vitest-environment jsdom
import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import React from "react";
import { render, screen, cleanup, fireEvent, waitFor, within } from "@testing-library/react";

const NOW = Date.now();
const iso = (msAgo: number) => new Date(NOW - msAgo).toISOString();
const denyEvent = { event_id: "evt-deny", flow_id: "f-deny", timestamp: iso(60e3), canonical_host: "blocked.target.local", http_method: "GET", content_type: null, status_code: null, request_decision: "DENY", response_decision: null, execution_outcome: "BLOCKED_BEFORE_UPSTREAM", inspection_coverage: "INSPECTED", categories: ["UNAUTHORIZED_DESTINATION"], reason_codes: ["DENY_SECRET_EXPOSURE_OUTBOUND"], matched_rule_ids: ["SEC_AWS_ACCESS_KEY"], evidence_ids: [], model_invoked: false, model_version: "none", cache_hit: false, latency_ms: 1.15, safe_resolution: "Blocked by deterministic policy before upstream forwarding." };
const allowEvent = { ...denyEvent, event_id: "evt-allow", flow_id: "f-allow", canonical_host: "target.local", content_type: "application/json", status_code: 200, request_decision: "ALLOW", response_decision: "ALLOW", execution_outcome: "DELIVERED_TO_CLIENT", categories: [], reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"], matched_rule_ids: [], safe_resolution: "Allowed by deterministic policy." };
const mkCase = (id: string, status: string) => ({ case_id: id, destination_scope: `${id}.local`, flow_ids: ["a", "b"], timeline: [{ timestamp: iso(120e3), flow_id: "a", method: "GET", request_decision: "DENY", response_decision: null, outcome: "BLOCKED_BEFORE_UPSTREAM", reasons: ["DENY_HOST_DENYLISTED"] }], verified_evidence_ids: [], findings: ["DENY_HOST_DENYLISTED"], execution_outcomes: ["BLOCKED_BEFORE_UPSTREAM"], policy_version: "0.1.0", trust_context: "HIGH_CONCERN", epistemic_label: "POLICY_VIOLATION", review_status: status, safe_next_step: "Blocked before upstream." });
const mkAppr = (id: string, over: any = {}) => ({ approval_id: id, action_digest: "d".repeat(64), principal_id: "agent-live", task_id: "task-gw-1", tool_id: "docs.read_file", tool_revision: "1.0.0", resource_scope: "doc://public/handbook", destination: "docs.local", data_classification: "INTERNAL", expected_side_effect: "none", applicable_policy: "policy-x", evidence_ids_json: "[]", mandatory_prohibition: 0, status: "PENDING", expires_at: NOW / 1000 + 3600, consumed: 0, created_at: NOW / 1000 - 10, ...over });

const state: any = { cases: [mkCase("case-a", "pending-review")], approvals: [mkAppr("appr-1"), mkAppr("appr-2", { tool_id: "secrets.read", mandatory_prohibition: 1, resource_scope: "doc://secret/payroll" })] };
vi.mock("../../api", () => ({
  api: {
    health: vi.fn(async () => ({ status: "ok" })), overview: vi.fn(async () => ({ metrics: { observed_flows: 10, forwarded_requests: 5, blocked_requests: 2, withheld_responses: 0, warn_count: 1, unsupported_count: 3, p50_latency_ms: 1.2, p95_latency_ms: 9.1, model_invocations: 0, cache_hits: 0, queue_depth: 0 }, derived: {} })),
    knowledgeHealth: vi.fn(async () => ({ knowledge_revision: 329 })), runtimeSupervisor: vi.fn(async () => ({ profile: "balanced", models: {} })),
    activity: vi.fn(async () => ({ events: [denyEvent, allowEvent], count: 2 })), eventDetail: vi.fn(async (id: string) => ({ event: id === "evt-deny" ? denyEvent : allowEvent, trace: null })),
    inbox: vi.fn(async () => ({ cases: state.cases, count: state.cases.length })), inboxReview: vi.fn(async (id: string, status: string) => { state.cases = state.cases.map((c: any) => (c.case_id === id ? { ...c, review_status: status } : c)); return { ok: true }; }), submitFeedback: vi.fn(async () => ({ ok: true })),
    governanceApprovals: vi.fn(async () => ({ approvals: state.approvals })), decideApproval: vi.fn(async () => ({ ok: true })),
    toolPassports: vi.fn(async () => ({ passports: [{ publisher_provenance: "verified:mira-lab", server_identity: "synth", package_integrity: "local-binary", tool_schema_integrity: "sha256:verified", reviewed_capabilities: ["read"], known_side_effects: ["increments_synthetic_counter"], vulnerability_evidence: [], evidence_coverage: "SUFFICIENT", task_authorization: "task-gw-1", current_tool_revision: "1.0.0", schema_drift_detected: false }] })),
    agents: vi.fn(async () => ({ agents: [{ agent_id: "agent-live", display_name: "LiveAgent", principal_type: "AGENT", runtime_origin: "local", trust_tier: "STANDARD", status: "ACTIVE", created_at: NOW / 1000 - 5000 }] })),
    tasks: vi.fn(async () => ({ tasks: [{ task_id: "task-1", agent_id: "agent-live", objective_summary: "Read the docs", allowed_domains: ["docs.local"], allowed_tools: ["http_fetch"], allowed_actions: ["read"], allowed_methods: ["GET"], max_data_class: "INTERNAL", state: "ACTIVE", expires_at: NOW / 1000 + 600, budget: { max_requests: 3, max_bytes_out: 4096 }, delegation_depth: 0, signature_alg: "HMAC-SHA256" }] })), revokeTask: vi.fn(async () => ({ ok: true })),
  },
}));

import { api } from "../../api";
import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import type { Locale } from "../types";
import OverviewC from "./OverviewC";
import InboxC from "./InboxC";
import InvestigationC from "./InvestigationC";
import AiConnectionsC from "./AiConnectionsC";
import { availableActions } from "./AiConnectionsC";
import { normApproval } from "../data";
import { allKeys } from "../i18n";
import "./strings";

const nav = vi.fn();
const wrap = (ui: React.ReactElement, locale: Locale = "en", preset: any = "personal") => render(<V3Context.Provider value={{ locale, preset, proto: "C", navigate: nav }}><ToastHost>{ui}</ToastHost></V3Context.Provider>);
beforeEach(() => { state.cases = [mkCase("case-a", "pending-review")]; nav.mockClear(); (api.inboxReview as any).mockClear(); (api.submitFeedback as any).mockClear(); (api.decideApproval as any).mockClear(); (api.inboxReview as any).mockImplementation(async (id: string, status: string) => { state.cases = state.cases.map((c: any) => (c.case_id === id ? { ...c, review_status: status } : c)); return { ok: true }; }); });
afterEach(() => cleanup());

describe("Overview (Atelier): three questions, honest coverage", () => {
  it("asks the three questions and never claims more than the API reports", async () => {
    wrap(<OverviewC navigate={nav} preset="personal" locale="en" />);
    expect(await screen.findByRole("heading", { name: "What is protected?" })).toBeTruthy(); expect(screen.getByRole("heading", { name: "What isn't?" })).toBeTruthy(); expect(screen.getByRole("heading", { name: "What needs you?" })).toBeTruthy();
    expect(await screen.findByText(/reporting enforcement on 1 of 3 surfaces/)).toBeTruthy();
    expect(screen.getAllByText("Not reported to the Hub").length).toBeGreaterThanOrEqual(2);                 // Browser Guard + MCP Gateway
    expect(screen.getByText(/QUIC \/ HTTP3/)).toBeTruthy(); expect(screen.getByText(/3 flows in this window passed through without inspection/)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/you are safe|you're safe|fully protected|all clear/i);
    expect(screen.queryByText(/Nothing is waiting for you/)).toBeNull();                                      // 1 case + 2 approvals are waiting
    expect(screen.getByRole("button", { name: "Review 1 cases" })).toBeTruthy(); expect(screen.getByRole("button", { name: "Decide 2 approvals" })).toBeTruthy();
  });
  it("explains recent activity as sentences from the real fields; Personal has no technical block, Developer does", async () => {
    const { unmount } = wrap(<OverviewC navigate={nav} preset="personal" locale="en" />);
    expect(await screen.findByText(/was blocked/)).toBeTruthy(); expect(screen.getByText(/request contained a secret-like value/)).toBeTruthy(); expect(screen.getByText(/was allowed/)).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Technical details" })).toBeNull(); expect(document.querySelector("canvas")).toBeNull();
    unmount(); wrap(<OverviewC navigate={nav} preset="developer" locale="en" />); expect(await screen.findByRole("heading", { name: "Technical details" })).toBeTruthy();
  });
  it("opens an event story from a sentence row", async () => {
    wrap(<OverviewC navigate={nav} preset="personal" locale="en" />); const links = await screen.findAllByRole("button", { name: /Open the story/ }); fireEvent.click(links[0]); expect(nav).toHaveBeenCalledWith({ page: "investigation", eventId: "evt-deny" });
  });
  it("renders in Vietnamese with real diacritics", async () => {
    wrap(<OverviewC navigate={nav} preset="personal" locale="vi" />, "vi");
    expect(await screen.findByRole("heading", { name: "Điều gì đang được bảo vệ?" })).toBeTruthy(); expect(screen.getByRole("heading", { name: "Điều gì chưa?" })).toBeTruthy(); expect(screen.getByRole("heading", { name: "Điều gì cần bạn?" })).toBeTruthy();
    await screen.findByText(/đã bị chặn/); expect(screen.getAllByText("Hub chưa nhận được thông tin này").length).toBeGreaterThanOrEqual(2);
  });
});

describe("Security Inbox board", () => {
  it("Mark resolved sends the real enum and moves the tile", async () => {
    wrap(<InboxC navigate={nav} preset="personal" locale="en" />); const tile = await screen.findByText("case-a.local");
    fireEvent.click(screen.getByRole("button", { name: "Mark resolved" })); await waitFor(() => expect(api.inboxReview).toHaveBeenCalledWith("case-a", "resolved"));
    const resolved = screen.getByRole("heading", { name: "Resolved" }).closest("section")!; expect(within(resolved).getByText("case-a.local")).toBeTruthy(); expect(tile).toBeTruthy();
    expect(await screen.findByText("Recorded. Policy is unchanged.")).toBeTruthy();
  });
  it("Dismiss as false positive records FALSE_POSITIVE feedback then rejects the case", async () => {
    wrap(<InboxC navigate={nav} preset="personal" locale="en" />); await screen.findByText("case-a.local");
    fireEvent.click(screen.getByRole("button", { name: "Dismiss as false positive" }));
    await waitFor(() => expect(api.submitFeedback).toHaveBeenCalledWith(expect.objectContaining({ feedback_type: "FALSE_POSITIVE", target_scope: "case-a.local", entity_id: "case-a" })));
    await waitFor(() => expect(api.inboxReview).toHaveBeenCalledWith("case-a", "rejected"));
  });
  it("rolls the tile back and shows an error toast when the real call fails", async () => {
    (api.inboxReview as any).mockImplementation(async () => { throw new Error("500 Internal Server Error"); });
    wrap(<InboxC navigate={nav} preset="personal" locale="en" />); await screen.findByText("case-a.local"); fireEvent.click(screen.getByRole("button", { name: "Mark resolved" }));
    expect(await screen.findByText(/Could not record that\. The case was put back\./)).toBeTruthy();
    const pending = screen.getByRole("heading", { name: "To review" }).closest("section")!; await waitFor(() => expect(within(pending).getByText("case-a.local")).toBeTruthy());
  });
  it("expands the story in place (no drawer) and uses buttons, not drag and drop", async () => {
    wrap(<InboxC navigate={nav} preset="personal" locale="en" />); await screen.findByText("case-a.local");
    fireEvent.click(screen.getByRole("button", { name: "See the story" })); expect(await screen.findByRole("heading", { name: "Why" })).toBeTruthy(); expect(screen.getByText(/Destination is on the blocklist/, { selector: "li" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull(); expect(document.querySelector("[draggable=true]")).toBeNull(); expect(screen.getByText(/No verified evidence attached/)).toBeTruthy();
  });
  it("shows an Unknown column only when a case has no review state", async () => {
    state.cases = [mkCase("case-a", "pending-review"), mkCase("case-u", "unknown")]; wrap(<InboxC navigate={nav} preset="personal" locale="en" />); await screen.findByText("case-a.local");
    expect(screen.getByRole("heading", { name: "Unknown" })).toBeTruthy(); cleanup(); state.cases = [mkCase("case-a", "pending-review")]; wrap(<InboxC navigate={nav} preset="personal" locale="en" />); await screen.findByText("case-a.local"); expect(screen.queryByRole("heading", { name: "Unknown" })).toBeNull();
  });
});

describe("AI Connections approvals", () => {
  it("never offers Approve for a mandatory prohibition (row or dialog) and has no 'always' option", async () => {
    wrap(<AiConnectionsC navigate={nav} preset="personal" locale="en" />); await screen.findByText(/doc:\/\/secret\/payroll/);
    const rows = screen.getAllByRole("listitem").filter((li) => li.className.includes("c-appr")); const mand = rows.find((r) => /secrets\.read/.test(r.textContent || ""))!; const normal = rows.find((r) => /docs\.read_file/.test(r.textContent || ""))!;
    expect(within(mand).queryByRole("button", { name: "Approve once" })).toBeNull(); expect(within(mand).getByText(/prohibited by mandatory policy/)).toBeTruthy(); expect(within(normal).getByRole("button", { name: "Approve once" })).toBeTruthy();
    fireEvent.click(within(mand).getByRole("button", { name: "Details" })); const dlg = await screen.findByRole("dialog");
    expect(within(dlg).queryByRole("button", { name: /Approve once/ })).toBeNull(); expect(within(dlg).getByRole("button", { name: /Deny this action/ })).toBeTruthy(); expect(within(dlg).getByText(/prohibited by mandatory policy/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /always|luôn/i })).toBeNull();
  });
  it("sends the admin token and the APPROVE_ONCE decision; the token field is a password input", async () => {
    wrap(<AiConnectionsC navigate={nav} preset="personal" locale="en" />); await screen.findByText(/docs\.read_file/);
    const normal = screen.getAllByRole("listitem").find((li) => li.className.includes("c-appr") && /docs\.read_file/.test(li.textContent || ""))!; fireEvent.click(within(normal).getByRole("button", { name: "Approve once" }));
    const dlg = await screen.findByRole("dialog"); const token = within(dlg).getByLabelText(/Admin token/) as HTMLInputElement; expect(token.type).toBe("password"); fireEvent.change(token, { target: { value: "demo-token" } });
    expect(within(dlg).getByText(/Any change invalidates this approval/)).toBeTruthy(); fireEvent.click(within(dlg).getByRole("button", { name: "Approve once" }));
    await waitFor(() => expect(api.decideApproval).toHaveBeenCalledWith("appr-1", "APPROVE_ONCE", "demo-token"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
  it("shows the backend refusal in plain words", async () => {
    (api.decideApproval as any).mockImplementationOnce(async () => { throw new Error('400 Bad Request: {"detail":"MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"}'); });
    wrap(<AiConnectionsC navigate={nav} preset="personal" locale="en" />); await screen.findByText(/docs\.read_file/);
    const normal = screen.getAllByRole("listitem").find((li) => li.className.includes("c-appr") && /docs\.read_file/.test(li.textContent || ""))!; fireEvent.click(within(normal).getByRole("button", { name: "Deny" }));
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: /Deny this action/ })); expect(await screen.findByText(/prohibited by mandatory policy, so it cannot be approved/)).toBeTruthy();
  });
  it("labels the tool passport as sample data and states the mediation limits; limits say usage is not reported", async () => {
    wrap(<AiConnectionsC navigate={nav} preset="personal" locale="en" />); expect((await screen.findAllByText("Sample data")).length).toBeGreaterThan(0); expect(screen.getByText("Gateway-mediated")).toBeTruthy(); expect(screen.getByText("Advisory")).toBeTruthy(); expect(screen.getByText("Not supported")).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "See all 10 checks" })); expect(screen.getByText("Where it comes from")).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "Show limits and scope" })); expect(screen.getByText(/Limits \(usage not reported to the Hub\)/)).toBeTruthy();
  });
  it("availableActions: pending → approve/deny, mandatory → deny only, approved-unused → revoke, others none", () => {
    expect(availableActions(normApproval(mkAppr("x")))).toEqual(["approve", "deny"]); expect(availableActions(normApproval(mkAppr("x", { mandatory_prohibition: 1 })))).toEqual(["deny"]);
    expect(availableActions(normApproval(mkAppr("x", { status: "APPROVED_ONCE" })))).toEqual(["revoke"]); expect(availableActions(normApproval(mkAppr("x", { status: "APPROVED_ONCE", consumed: 1 })))).toEqual([]); expect(availableActions(normApproval(mkAppr("x", { status: "DENIED" })))).toEqual([]);
  });
});

describe("Investigation story", () => {
  it("DENY event: six numbered steps with the real reason, rule and outcome", async () => {
    wrap(<InvestigationC navigate={nav} preset="personal" locale="en" eventId="evt-deny" />);
    for (const q of ["What happened?", "What did MIRA decide?", "Why?", "What evidence was used?", "What actually happened to the traffic?", "What should I do next?"]) expect(await screen.findByRole("heading", { name: q })).toBeTruthy();
    expect(screen.getAllByText("Blocked").length).toBeGreaterThan(0); expect(screen.getByText("Request contained a secret-like value")).toBeTruthy(); expect(screen.getByText("DENY_SECRET_EXPOSURE_OUTBOUND")).toBeTruthy(); expect(screen.getByText("SEC_AWS_ACCESS_KEY")).toBeTruthy();
    expect(screen.getByText("Stopped before sending")).toBeTruthy(); expect(screen.getByText(/Blocked by deterministic policy before upstream forwarding\./)).toBeTruthy(); expect(screen.getByText(/AI model consulted: no/)).toBeTruthy();
    expect(screen.queryByText("UNKNOWN")).toBeNull();
  });
  it("ALLOW event: Allowed / No policy rule matched / Delivered", async () => {
    wrap(<InvestigationC navigate={nav} preset="personal" locale="en" eventId="evt-allow" />); expect(await screen.findByText("No policy rule matched")).toBeTruthy();
    expect(screen.getAllByText("Allowed").length).toBeGreaterThan(0); expect(screen.getByText("Delivered")).toBeTruthy(); expect(screen.getByText(/Response: Allowed/)).toBeTruthy();
  });
  it("Report a mistake sends FALSE_POSITIVE feedback with the event id when no inbox case matches; trace is collapsed with an explicit fast-path message", async () => {
    wrap(<InvestigationC navigate={nav} preset="personal" locale="en" eventId="evt-allow" />); await screen.findByText("No policy rule matched");
    fireEvent.click(screen.getByRole("button", { name: "Report a mistake" })); await waitFor(() => expect(api.submitFeedback).toHaveBeenCalledWith(expect.objectContaining({ feedback_type: "FALSE_POSITIVE", entity_id: "evt-allow", target_scope: "target.local" })));
    expect(screen.queryByText(/No stage trace was recorded/)).toBeNull(); fireEvent.click(screen.getByRole("button", { name: "Technical trace" })); expect(screen.getByText(/No stage trace was recorded for this event \(fast path\)\./)).toBeTruthy();
  });
  it("renders the DENY story in Vietnamese", async () => {
    wrap(<InvestigationC navigate={nav} preset="personal" locale="vi" eventId="evt-deny" />, "vi"); expect(await screen.findByRole("heading", { name: "MIRA đã quyết định gì?" })).toBeTruthy(); expect(screen.getByText("Yêu cầu chứa giá trị giống khóa bí mật")).toBeTruthy(); expect(screen.getByText("Đã dừng trước khi gửi")).toBeTruthy();
  });
});

describe("strings", () => {
  const sources = (import.meta as any).glob("./*.tsx", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
  it("every literal c.* key used in the C components exists in EN and VI, and EN/VI c.* keys match", () => {
    const used = new Set<string>(); for (const [file, src] of Object.entries(sources)) { if (file.includes(".test.")) continue; for (const m of src.matchAll(/["'`](c\.[A-Za-z0-9_.]+)["'`]/g)) used.add(m[1]); }
    const en = new Set(allKeys("en").filter((k) => k.startsWith("c."))); const vi = new Set(allKeys("vi").filter((k) => k.startsWith("c.")));
    expect([...used].filter((k) => !k.endsWith(".") && !en.has(k))).toEqual([]); expect([...en].filter((k) => !vi.has(k))).toEqual([]); expect([...vi].filter((k) => !en.has(k))).toEqual([]);
  });
  it("dynamic key families are complete", () => {
    const en = new Set(allKeys("en")); const need = [...["quic", "pinned", "ws", "nonhttp", "remoteMcp"].map((k) => `c.nc.${k}`), ...["1h", "24h", "7d"].map((r) => `c.act.range.${r}`), ...["allow", "hold", "deny", "unknown"].map((v) => `c.act.verb.${v}`),
      ...["inbox", "web", "ai", "appearance"].flatMap((k) => [`c.do.${k}`, `c.do.${k}.d`]), ...["pending", "resolved", "rejected", "unknown"].flatMap((k) => [`c.inbox.col.${k}`, `c.inbox.col.${k}.d`]),
      ...["gateway", "advisory", "unsupported"].flatMap((k) => [`c.ai.med.${k}`, `c.ai.med.${k}.d`]), ...["observed", "forwarded", "blocked", "withheld", "warn", "unsupported"].map((k) => `c.tech.${k}`), ...["requests", "out", "in", "external", "writes", "tools", "duration"].map((k) => `c.ai.b.${k}`)];
    expect(need.filter((k) => !en.has(k))).toEqual([]);
  });
});
