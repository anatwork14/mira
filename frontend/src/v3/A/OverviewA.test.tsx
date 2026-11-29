// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import React from "react";
import { render, screen, cleanup, within } from "@testing-library/react";

vi.mock("../../api", () => ({ api: { health: vi.fn(), overview: vi.fn(), knowledgeHealth: vi.fn(), runtimeSupervisor: vi.fn(), activity: vi.fn(), inbox: vi.fn(), governanceApprovals: vi.fn(), toolPassports: vi.fn() } }));
import { api } from "../../api";
import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import type { Locale, PresetId } from "../types";
import "./strings";
import OverviewA from "./OverviewA";

const A = api as any; const nowIso = (off = 0) => new Date(Date.now() - off).toISOString();
const ev = (id: string, host: string, req: string, res: string | null, outcome: string, code: string) => ({ event_id: id, flow_id: id, timestamp: nowIso(60e3), canonical_host: host, http_method: "GET", request_decision: req, response_decision: res, execution_outcome: outcome, inspection_coverage: "INSPECTED", categories: [], reason_codes: [code], matched_rule_ids: [], latency_ms: 1 });
const mkCase = (id: string, scope: string, decision: string, code: string, review = "pending-review", off = 120e3) => ({ case_id: id, destination_scope: scope, flow_ids: ["a"], timeline: [{ timestamp: nowIso(off), flow_id: "a", method: "GET", request_decision: decision, response_decision: null, outcome: "FORWARDED", reasons: [code] }], verified_evidence_ids: [], findings: [code], execution_outcomes: ["FORWARDED"], policy_version: "0.1.0", trust_context: null, epistemic_label: "OBSERVATION", review_status: review, safe_next_step: "" });
const appr = { approval_id: "appr-1", action_digest: "a".repeat(64), principal_id: "agent-live", task_id: "t1", tool_id: "docs.read_file", tool_revision: "1.0.0", resource_scope: "doc://x", destination: "docs.local", data_classification: "INTERNAL", expected_side_effect: "none", applicable_policy: "p", evidence_ids_json: "[]", mandatory_prohibition: 0, status: "PENDING", expires_at: Date.now() / 1000 + 3600, consumed: 0, created_at: Date.now() / 1000 - 60 };

function setup(o: { cases?: any[]; approvals?: any[]; events?: any[] } = {}) {
  const { cases = [], approvals = [], events = [ev("e1", "blocked.target.local", "DENY", null, "BLOCKED_BEFORE_UPSTREAM", "DENY_HOST_DENYLISTED"), ev("e2", "target.local", "ALLOW", "ALLOW", "DELIVERED_TO_CLIENT", "ALLOW_DETERMINISTIC_CLEAN"), ev("e3", "packages.local", "WARN", null, "HELD_WARN", "WARN_FLAG_OVERSIZED_PAYLOAD")] } = o;
  A.health.mockResolvedValue({ status: "ok" }); A.overview.mockResolvedValue({ metrics: { observed_flows: 288, forwarded_requests: 123, blocked_requests: 24, withheld_responses: 8, warn_count: 6, unsupported_count: 0, p50_latency_ms: 1.25, p95_latency_ms: 14.4, model_invocations: 0, cache_hits: 0, cache_misses: 0, queue_depth: 0 }, derived: {} });
  A.knowledgeHealth.mockResolvedValue({ knowledge_revision: 329 }); A.runtimeSupervisor.mockResolvedValue({ profile: "balanced", models: {} });
  A.activity.mockResolvedValue({ events, count: events.length }); A.inbox.mockResolvedValue({ cases, count: cases.length }); A.governanceApprovals.mockResolvedValue({ approvals }); A.toolPassports.mockResolvedValue({ passports: [] });
}
const nav = vi.fn();
function wrap(locale: Locale = "en", preset: PresetId = "personal") { return render(<V3Context.Provider value={{ locale, preset, proto: "A", navigate: () => {} }}><ToastHost><OverviewA navigate={nav} preset={preset} locale={locale} /></ToastHost></V3Context.Provider>); }
beforeEach(() => { vi.clearAllMocks(); setup(); }); afterEach(() => cleanup());

describe("Overview (worker B): honest attention list, readable recent activity", () => {
  it("lists only cases with a policy concern as 'needs attention' (DENY first, then pending approvals); ALLOW-only cases are counted, not listed", async () => {
    setup({ cases: [mkCase("c-allow", "evil.local", "ALLOW", "ALLOW_DETERMINISTIC_CLEAN", "pending-review", 10e3), mkCase("c-deny", "blocked.target.local", "DENY", "DENY_HOST_DENYLISTED", "pending-review", 600e3)], approvals: [appr] });
    wrap(); const sec = (await screen.findByRole("heading", { name: "Needs attention" })).closest("section")!;
    const rows = within(sec).getAllByRole("button").filter((b) => b.className.includes("a-row--need"));
    expect(rows.length).toBe(2);                                  // DENY case + pending approval; not the ALLOW-only case
    expect(rows[0].textContent).toContain("blocked.target.local"); expect(rows[1].textContent).toContain("docs.read_file");
    expect(within(sec).queryByText("evil.local")).toBeNull();
    expect(within(sec).getByText("1 more case(s) with no policy concern are waiting for review.")).toBeTruthy();
  });
  it("says nothing needs attention (without 'safe' wording) when only ALLOW observations are pending", async () => {
    setup({ cases: [mkCase("c-allow", "evil.local", "ALLOW", "ALLOW_DETERMINISTIC_CLEAN")] }); wrap();
    expect(await screen.findByText("Nothing needs your attention right now.")).toBeTruthy(); expect(document.body.textContent!.toLowerCase()).not.toMatch(/you are safe|you're safe|all clear|fully protected/);
  });
  it("summarises the decisions in the selected period with real counts and plain wording", async () => {
    wrap(); expect(await screen.findByText("Latest 3 decisions in this period: 1 allowed, 1 blocked, 1 held.")).toBeTruthy();
    expect(screen.getByText("Stopped before sending")).toBeTruthy(); expect(screen.getByText("Destination is on the blocklist")).toBeTruthy();   // outcome + reason as sentences, not codes
    expect(document.body.textContent).not.toMatch(/Fast Path|Smart Path/i);
  });
  it("recent list always includes the latest blocked decision even when newer decisions were all ALLOW", async () => {
    const allows = Array.from({ length: 10 }, (_, i) => ({ ...ev(`a${i}`, `ok${i}.local`, "ALLOW", "ALLOW", "DELIVERED_TO_CLIENT", "ALLOW_DETERMINISTIC_CLEAN"), timestamp: nowIso(1000 * (i + 1)) }));
    const old = { ...ev("d1", "old-blocked.local", "DENY", null, "BLOCKED_BEFORE_UPSTREAM", "DENY_HOST_DENYLISTED"), timestamp: nowIso(3600e3) };
    setup({ events: [...allows, old] }); wrap(); const sec = (await screen.findByRole("heading", { name: "Recent decisions" })).closest("section")!;
    expect(within(sec).getByText("old-blocked.local")).toBeTruthy(); expect(within(sec).getAllByRole("button").filter((b) => b.className.includes("a-row--event")).length).toBe(8);
    expect(within(sec).getByText("Newest decisions, plus the latest blocked and held ones, in time order.")).toBeTruthy();
  });
  it("labels totals as all-time and the coverage scope as 'only what MIRA Core reports'", async () => {
    wrap(); expect(await screen.findByText("Totals across all recorded activity (not filtered by the period above).")).toBeTruthy();
    expect(screen.getByText(/only what MIRA Core reports/)).toBeTruthy(); expect(screen.getByText(/288 observed/)).toBeTruthy();
  });
  it("renders the new copy in Vietnamese", async () => {
    setup({ cases: [mkCase("c-allow", "evil.local", "ALLOW", "ALLOW_DETERMINISTIC_CLEAN")] }); wrap("vi");
    expect(await screen.findByText(/Đây chỉ là những gì MIRA Core báo/)).toBeTruthy(); expect(screen.getByText("Còn 1 trường hợp không có vấn đề chính sách đang chờ xem xét.")).toBeTruthy();
    expect(screen.getByText("3 quyết định gần nhất trong khoảng này: 1 cho phép, 1 đã chặn, 1 tạm giữ.")).toBeTruthy();
  });
});
