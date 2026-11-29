// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import React from "react";
// @ts-ignore node builtin: only used by vitest (the app tsconfig has no node types)
import fs from "node:fs";
// @ts-ignore node builtin: only used by vitest
import path from "node:path";
import { render, screen, cleanup, waitFor, fireEvent, within } from "@testing-library/react";

vi.mock("../../api", () => ({
  api: {
    health: vi.fn(), overview: vi.fn(), knowledgeHealth: vi.fn(), runtimeSupervisor: vi.fn(), activity: vi.fn(), inbox: vi.fn(), inboxReview: vi.fn(), submitFeedback: vi.fn(),
    governanceApprovals: vi.fn(), decideApproval: vi.fn(), toolPassports: vi.fn(), agents: vi.fn(), tasks: vi.fn(), revokeTask: vi.fn(), eventDetail: vi.fn(),
  },
}));
import { api } from "../../api";
import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import { allKeys, hasKey } from "../i18n";
import type { Locale, PresetId } from "../types";
import "./strings";
import OverviewA from "./OverviewA";
import InboxA from "./InboxA";
import ActivityA from "./ActivityA";
import AiConnectionsA from "./AiConnectionsA";
import ShellA from "./Shell";

const A = api as any;
const nowIso = () => new Date().toISOString();
const evDeny = { event_id: "e1", flow_id: "f1", timestamp: nowIso(), canonical_host: "blocked.target.local", http_method: "GET", content_type: "text/html", status_code: null, request_decision: "DENY", response_decision: null, execution_outcome: "BLOCKED_BEFORE_UPSTREAM", inspection_coverage: "INSPECTED", categories: ["UNAUTHORIZED_DESTINATION"], reason_codes: ["DENY_HOST_DENYLISTED"], matched_rule_ids: ["RULE_DENYLIST:blocked.target.local"], evidence_ids: [], model_invoked: false, model_version: "none", cache_hit: false, latency_ms: 1.2, safe_resolution: "Blocked by deterministic policy before upstream forwarding." };
const evAllow = { ...evDeny, event_id: "e2", canonical_host: "target.local", request_decision: "ALLOW", response_decision: "ALLOW", execution_outcome: "DELIVERED_TO_CLIENT", categories: [], reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"], matched_rule_ids: [], safe_resolution: "Allowed by deterministic policy." };
const evMixed = { ...evAllow, event_id: "e3", canonical_host: "packages.local", request_decision: "ALLOW", response_decision: "DENY", execution_outcome: "WITHHELD_FROM_CLIENT", reason_codes: ["DENY_PROMPT_INJECTION_DETECTED"] };
const aCase = { case_id: "case-1", destination_scope: "blocked.target.local", flow_ids: ["f1", "f2"], timeline: [{ timestamp: nowIso(), flow_id: "f1", method: "GET", request_decision: "DENY", response_decision: null, outcome: "BLOCKED_BEFORE_UPSTREAM", reasons: ["DENY_HOST_DENYLISTED"] }], verified_evidence_ids: [], findings: ["DENY_HOST_DENYLISTED"], execution_outcomes: ["BLOCKED_BEFORE_UPSTREAM"], policy_version: "0.1.0", trust_context: "HIGH_CONCERN", epistemic_label: "POLICY_VIOLATION", review_status: "pending-review", safe_next_step: "Review the destination before adding an exception." };
const appr = (over: any = {}) => ({ approval_id: "appr-1", action_digest: "a".repeat(64), principal_id: "agent-live", task_id: "task-gw-1", tool_id: "docs.read_file", tool_revision: "1.0.0", resource_scope: "doc://public/handbook", destination: "docs.local", data_classification: "INTERNAL", expected_side_effect: "none (read-only)", applicable_policy: "approval-required", evidence_ids_json: "[]", mandatory_prohibition: 0, status: "PENDING", expires_at: Date.now() / 1000 + 3600, consumed: 0, created_at: Date.now() / 1000 - 60, ...over });

function setup(opts: { health?: boolean; events?: any[]; cases?: any[]; approvals?: any[] } = {}) {
  const { health = true, events = [evDeny, evAllow], cases = [aCase], approvals = [appr(), appr({ approval_id: "appr-2", tool_id: "secrets.read", mandatory_prohibition: 1 })] } = opts;
  A.health.mockImplementation(async () => { if (!health) throw new Error("Failed to fetch"); return { status: "ok" }; });
  A.overview.mockResolvedValue({ metrics: { observed_flows: 288, forwarded_requests: 123, blocked_requests: 24, withheld_responses: 8, warn_count: 6, unsupported_count: 0, p50_latency_ms: 1.25, p95_latency_ms: 14.4, model_invocations: 0, cache_hits: 0, cache_misses: 0, queue_depth: 0 }, derived: {} });
  A.knowledgeHealth.mockResolvedValue({ knowledge_revision: 329 }); A.runtimeSupervisor.mockResolvedValue({ profile: "balanced", models: { qwen: { state: "READY" } } });
  A.activity.mockResolvedValue({ events, count: events.length }); A.inbox.mockResolvedValue({ cases, count: cases.length }); A.governanceApprovals.mockResolvedValue({ approvals });
  A.toolPassports.mockResolvedValue({ passports: [{ publisher_provenance: "verified:mira-lab", server_identity: "synth", package_integrity: "local-binary", tool_schema_integrity: "sha256:verified", reviewed_capabilities: ["read"], known_side_effects: [], vulnerability_evidence: [], evidence_coverage: "SUFFICIENT", task_authorization: "task-gw-1", current_tool_revision: "1.0.0", schema_drift_detected: false }] });
  A.agents.mockResolvedValue({ agents: [{ agent_id: "agent-live", display_name: "LiveAgent", principal_type: "AGENT", runtime_origin: "local", trust_tier: "STANDARD", status: "ACTIVE", created_at: 1795824303 }] });
  A.tasks.mockResolvedValue({ tasks: [] }); A.inboxReview.mockResolvedValue({ ok: true }); A.submitFeedback.mockResolvedValue({ ok: true }); A.decideApproval.mockResolvedValue({ ok: true });
  A.eventDetail.mockImplementation(async (id: string) => ({ event: [evDeny, evAllow, evMixed].find((e) => e.event_id === id), trace: null }));
}
function wrap(ui: React.ReactElement, locale: Locale = "en", preset: PresetId = "personal") {
  return render(<V3Context.Provider value={{ locale, preset, proto: "A", navigate: () => {} }}><ToastHost>{ui}</ToastHost></V3Context.Provider>);
}
const nav = vi.fn();
beforeEach(() => { vi.clearAllMocks(); setup(); });
afterEach(() => cleanup());

describe("A strings", () => {
  it("every a.* key used in the A sources exists in EN and VI, and the locales match", () => {
    const dir = path.dirname(new URL(import.meta.url).pathname); const keys = new Set<string>();
    for (const f of (fs.readdirSync(dir) as string[]).filter((x: string) => x.endsWith(".tsx") && !x.endsWith(".test.tsx"))) for (const m of fs.readFileSync(path.join(dir, f), "utf8").matchAll(/"(a\.[A-Za-z0-9_.]+)"/g)) keys.add(m[1]);
    expect(keys.size).toBeGreaterThan(100);
    expect([...keys].filter((k) => !hasKey("en", k) || !hasKey("vi", k))).toEqual([]);
    const en = allKeys("en").filter((k) => k.startsWith("a.")), vi_ = new Set(allKeys("vi").filter((k) => k.startsWith("a.")));
    expect(en.filter((k) => !vi_.has(k))).toEqual([]); expect(vi_.size).toBe(en.length);
  });
});

describe("Overview honesty (spec A.4, §0.7)", () => {
  it("claims enforcement only on surfaces the API reports (proxy active => 1 of 3) and marks the rest as not reported", async () => {
    wrap(<OverviewA navigate={nav} preset="personal" locale="en" />);
    expect(await screen.findByRole("heading", { level: 1, name: "MIRA is enforcing on 1 of 3 surfaces." })).toBeTruthy();
    expect(screen.getAllByText("Not reported to the Hub").length).toBeGreaterThanOrEqual(1);   // Browser Guard
    expect(screen.getByText(/tool passport\(s\) in the API · Sample data/)).toBeTruthy();          // MCP row is labelled as sample data
    expect(screen.getByText("QUIC/HTTP3, pinned TLS, WebSockets, non-HTTP traffic, remote MCP servers.")).toBeTruthy();
    expect(document.body.textContent!.toLowerCase()).not.toMatch(/you are safe|you're safe|fully protected|all clear/);
  });
  it("says 0 of 3 when there is no recent decision and 'Cannot reach MIRA Core' when health fails", async () => {
    setup({ events: [] }); wrap(<OverviewA navigate={nav} preset="personal" locale="en" />);
    expect(await screen.findByRole("heading", { level: 1, name: "MIRA is enforcing on 0 of 3 surfaces." })).toBeTruthy(); cleanup();
    setup({ health: false }); wrap(<OverviewA navigate={nav} preset="personal" locale="en" />);
    expect(await screen.findByRole("heading", { level: 1, name: "Cannot reach MIRA Core" })).toBeTruthy();
    expect(screen.queryByText(/is enforcing on/)).toBeNull();
  });
  it("renders no chart/donut and shows totals from overview.metrics; Developer preset adds Pipeline text row", async () => {
    wrap(<OverviewA navigate={nav} preset="developer" locale="en" />);
    expect(await screen.findByText(/288 observed · 123 sent · 24 stopped · 8 withheld · 6 held/)).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Pipeline" })).toBeTruthy(); expect(document.querySelector("canvas,svg[role='img'] .echarts")).toBeNull();
  });
  it("lists attention items (pending cases + pending approvals) and navigates to them", async () => {
    wrap(<OverviewA navigate={nav} preset="personal" locale="en" />);
    fireEvent.click((await screen.findAllByText("blocked.target.local"))[0].closest("button")!); expect(nav).toHaveBeenCalledWith({ page: "inbox", caseId: "case-1" });
  });
  it("renders in Vietnamese", async () => {
    wrap(<OverviewA navigate={nav} preset="personal" locale="vi" />, "vi");
    expect(await screen.findByRole("heading", { level: 1, name: "MIRA đang bảo vệ trên 1/3 bề mặt." })).toBeTruthy();
    expect(screen.getByText("Hub chưa nhận được thông tin này")).toBeTruthy(); expect(screen.getByText("Quyết định gần đây")).toBeTruthy();
  });
});

describe("Security Inbox dispatch column is truthful", () => {
  it("shows Mixed counts and every outcome, none hidden", async () => {
    const tl = (o: string) => ({ ...aCase.timeline[0], outcome: o });
    setup({ cases: [{ ...aCase, timeline: [tl("BLOCKED_BEFORE_UPSTREAM"), tl("BLOCKED_BEFORE_UPSTREAM"), tl("DELIVERED_TO_CLIENT"), tl("WITHHELD_FROM_CLIENT")], execution_outcomes: ["BLOCKED_BEFORE_UPSTREAM", "DELIVERED_TO_CLIENT", "WITHHELD_FROM_CLIENT"] }] });
    wrap(<InboxA navigate={nav} preset="personal" locale="en" />);
    expect(await screen.findByText("Mixed: 2 stopped before sending / 1 delivered")).toBeTruthy();
    expect(screen.getByText(/Stopped before sending ×2 · Response withheld · Delivered/)).toBeTruthy();
  });
});

describe("Security Inbox sends the real API payloads (spec A.5)", () => {
  it("Mark resolved => POST review {status:'resolved'} and the toast says policy is unchanged", async () => {
    wrap(<InboxA navigate={nav} preset="personal" locale="en" caseId="case-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Mark resolved" }));
    await waitFor(() => expect(A.inboxReview).toHaveBeenCalledWith("case-1", "resolved")); expect(await screen.findByText("Recorded. Policy is unchanged.")).toBeTruthy();
  });
  it("Dismiss as false positive => FALSE_POSITIVE feedback with scope + case id, then review 'rejected'", async () => {
    wrap(<InboxA navigate={nav} preset="personal" locale="en" caseId="case-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Dismiss as false positive" })); fireEvent.click(screen.getByRole("button", { name: "Confirm dismissal" }));
    await waitFor(() => expect(A.inboxReview).toHaveBeenCalledWith("case-1", "rejected"));
    expect(A.submitFeedback).toHaveBeenCalledWith(expect.objectContaining({ feedback_type: "FALSE_POSITIVE", target_scope: "blocked.target.local", entity_id: "case-1", reason: expect.any(String) }));
    expect(A.submitFeedback.mock.invocationCallOrder[0]).toBeLessThan(A.inboxReview.mock.invocationCallOrder[0]);
  });
  it("Reopen sends 'pending-review' for a resolved case; tabs show counts; only 25 rows per page", async () => {
    setup({ cases: [{ ...aCase, review_status: "resolved" }] }); wrap(<InboxA navigate={nav} preset="personal" locale="en" caseId="case-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Reopen" })); await waitFor(() => expect(A.inboxReview).toHaveBeenCalledWith("case-1", "pending-review")); cleanup();
    const many = Array.from({ length: 30 }, (_, i) => ({ ...aCase, case_id: `c${i}`, destination_scope: `h${i}.local` })); setup({ cases: many }); wrap(<InboxA navigate={nav} preset="personal" locale="en" />);
    await screen.findByText("h0.local"); expect(screen.getAllByRole("row").length).toBe(26); /* header + 25 (Inbox is a table now; edited by WORKER B) */ expect(screen.getByText("Page 1 of 2")).toBeTruthy();
    expect(screen.getByRole("tab", { name: /To review\s*30/ })).toBeTruthy();
  });
  it("shows the failure detail when the API refuses", async () => {
    A.inboxReview.mockRejectedValueOnce(new Error('400 Bad Request: {"detail":"CASE_NOT_FOUND"}')); wrap(<InboxA navigate={nav} preset="personal" locale="en" caseId="case-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Mark resolved" })); expect(await screen.findByText(/Could not record: CASE_NOT_FOUND/)).toBeTruthy();
  });
});

describe("AI Connections approvals (spec A.7)", () => {
  it("a normal pending approval: Approve once + Deny; the typed admin token is sent as the header argument; there is no 'always' option", async () => {
    wrap(<AiConnectionsA navigate={nav} preset="admin" locale="en" />);
    fireEvent.click((await screen.findByText("docs.read_file")).closest("button")!); const dlg = await screen.findByRole("dialog");
    expect(within(dlg).getByRole("button", { name: "Approve once" })).toBeTruthy(); expect(within(dlg).getByRole("button", { name: "Deny" })).toBeTruthy();
    expect(dlg.textContent!.toLowerCase()).not.toContain("always"); expect((within(dlg).getByLabelText("Admin token") as HTMLInputElement).type).toBe("password");
    fireEvent.change(within(dlg).getByLabelText("Admin token"), { target: { value: "tok-123" } }); fireEvent.click(within(dlg).getByRole("button", { name: "Approve once" }));
    await waitFor(() => expect(A.decideApproval).toHaveBeenCalledWith("appr-1", "APPROVE_ONCE", "tok-123")); expect(await screen.findByText("Recorded. Policy is unchanged.")).toBeTruthy();
  });
  it("a mandatory prohibition shows the banner and renders NO Approve button", async () => {
    wrap(<AiConnectionsA navigate={nav} preset="admin" locale="en" />);
    fireEvent.click((await screen.findByText("secrets.read")).closest("button")!); const dlg = await screen.findByRole("dialog");
    expect(within(dlg).getByText(/prohibited by mandatory policy and cannot be approved/)).toBeTruthy(); expect(within(dlg).queryByRole("button", { name: "Approve once" })).toBeNull();
    expect(within(dlg).getByRole("button", { name: "Deny" })).toBeTruthy();
  });
  it("backend errors are shown verbatim plus a plain sentence; the token is cleared when the dialog is reopened", async () => {
    A.decideApproval.mockRejectedValueOnce(new Error('400 Bad Request: {"detail":"MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"}'));
    wrap(<AiConnectionsA navigate={nav} preset="admin" locale="en" />);
    fireEvent.click((await screen.findByText("docs.read_file")).closest("button")!); let dlg = await screen.findByRole("dialog");
    fireEvent.change(within(dlg).getByLabelText("Admin token"), { target: { value: "secret-token" } }); fireEvent.click(within(dlg).getByRole("button", { name: "Deny" }));
    expect(await within(dlg).findByText("MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN")).toBeTruthy(); expect(within(dlg).getByText(/cannot be approved/)).toBeTruthy();
    fireEvent.click(within(dlg).getByLabelText("Close")); expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByText("docs.read_file").closest("button")!); dlg = await screen.findByRole("dialog"); expect((within(dlg).getByLabelText("Admin token") as HTMLInputElement).value).toBe("");
  });
  it("only an approved-once, unconsumed approval can be revoked; tools are labelled Sample data with 10 dimensions", async () => {
    setup({ approvals: [appr({ approval_id: "appr-9", status: "APPROVED_ONCE", consumed: 0 })] }); wrap(<AiConnectionsA navigate={nav} preset="admin" locale="en" />);
    fireEvent.click((await screen.findByText("docs.read_file")).closest("button")!); const dlg = await screen.findByRole("dialog");
    expect(within(dlg).getByRole("button", { name: "Revoke" })).toBeTruthy(); expect(within(dlg).queryByRole("button", { name: "Approve once" })).toBeNull(); fireEvent.click(within(dlg).getByLabelText("Close"));
    expect(screen.getAllByText("Sample data").length).toBeGreaterThan(0); fireEvent.click((await screen.findByText("synth")).closest("button")!);
    expect(screen.getByText("Publisher provenance")).toBeTruthy(); expect(screen.getByText("Current tool revision")).toBeTruthy(); expect(screen.getAllByText("Schema matches review").length).toBe(1);
  });
});

describe("Investigation shows request vs response decisions and reason sentences (spec A.6)", () => {
  it("blocked request: Blocked + 'Not reached' response + plain reason + raw code + rule + next step", async () => {
    wrap(<ActivityA navigate={nav} preset="personal" locale="en" eventId="e1" />); const dlg = await screen.findByRole("dialog");
    expect(await within(dlg).findByText("Destination is on the blocklist")).toBeTruthy(); expect(within(dlg).getByText("DENY_HOST_DENYLISTED")).toBeTruthy();
    expect(within(dlg).getByText("Not reached")).toBeTruthy(); expect(within(dlg).getAllByText("Blocked").length).toBeGreaterThan(0); expect(within(dlg).getByText("Stopped before sending")).toBeTruthy();
    expect(within(dlg).getByText("Blocked by deterministic policy before upstream forwarding.")).toBeTruthy(); expect(within(dlg).getByText("RULE_DENYLIST:blocked.target.local")).toBeTruthy();
    expect(within(dlg).getByText("No verified evidence attached; decided by deterministic policy.")).toBeTruthy(); expect(within(dlg).getByText("No stage trace was recorded for this event (fast path).")).toBeTruthy();
    fireEvent.click(within(dlg).getByRole("button", { name: "Open full page" })); expect(nav).toHaveBeenCalledWith({ page: "investigation", eventId: "e1" });
  });
  it("request ALLOW + response DENY: both phases listed separately, effective decision is Blocked, Vietnamese labels", async () => {
    wrap(<ActivityA navigate={nav} preset="personal" locale="vi" eventId="e3" />, "vi"); const dlg = await screen.findByRole("dialog");
    expect(await within(dlg).findByText("Nội dung giống nỗ lực chèn lệnh vào AI")).toBeTruthy(); expect(within(dlg).getByText("Cho phép")).toBeTruthy(); expect(within(dlg).getAllByText("Đã chặn").length).toBeGreaterThan(1);
    expect(within(dlg).getByText("Đã giữ lại phản hồi")).toBeTruthy();
  });
});

describe("Shell", () => {
  const shell = () => wrap(<ShellA route={{ page: "overview" }} navigate={nav} preset="personal" setPreset={() => {}} locale="en" setLocale={() => {}} connection="connected" retryConnection={() => {}} proto="A" setProto={() => {}} showProtoSwitch><div>content</div></ShellA>);
  it("has skip link, main landmark, grouped navigation with headings, connection status and the ⌘K search button", async () => {
    shell(); expect(screen.getByText("Skip to content")).toBeTruthy(); expect(document.getElementById("main")?.tagName).toBe("MAIN");
    for (const g of ["Workspace", "Protection", "Intelligence", "System"]) expect(screen.getAllByText(g).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /Overview/ }).getAttribute("aria-current")).toBe("page"); expect(screen.getByText("Connected to MIRA Core")).toBeTruthy(); expect(screen.getByRole("button", { name: /Search/ })).toBeTruthy();
  });
  it("Ctrl+K opens the palette: filters pages and recent hosts, arrow/Enter navigates, Escape returns focus", async () => {
    shell(); const btn = screen.getByRole("button", { name: /Search/ }); btn.focus(); fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const input = await screen.findByRole("combobox", { name: "Search pages and recent hosts" }); await waitFor(() => expect(document.activeElement).toBe(input)); await screen.findByText("blocked.target.local");
    fireEvent.change(input, { target: { value: "inbox" } }); expect(within(screen.getByRole("listbox", { name: "Search" })).getAllByRole("option").map((o) => o.textContent)).toEqual(["Security InboxPage"]);
    fireEvent.keyDown(input, { key: "Enter" }); expect(nav).toHaveBeenCalledWith({ page: "inbox" }); cleanup(); shell();
    fireEvent.keyDown(window, { key: "k", ctrlKey: true }); const i2 = await screen.findByRole("combobox", { name: "Search pages and recent hosts" }); await screen.findByText("target.local"); fireEvent.change(i2, { target: { value: "target" } });
    fireEvent.keyDown(i2, { key: "ArrowDown" }); fireEvent.keyDown(i2, { key: "Enter" }); expect(nav).toHaveBeenLastCalledWith(expect.objectContaining({ page: "activity", eventId: expect.any(String) }));
  });
  it("shows 'Cannot reach MIRA Core' with Retry when the connection is down", () => {
    const retry = vi.fn(); wrap(<ShellA route={{ page: "overview" }} navigate={nav} preset="personal" setPreset={() => {}} locale="en" setLocale={() => {}} connection="unreachable" retryConnection={retry} proto="A" setProto={() => {}} showProtoSwitch={false}><div /></ShellA>);
    expect(screen.getByText("Cannot reach MIRA Core")).toBeTruthy(); fireEvent.click(screen.getByRole("button", { name: "Retry" })); expect(retry).toHaveBeenCalled();
  });
});
