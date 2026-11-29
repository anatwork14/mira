// @vitest-environment jsdom
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup, waitFor, within } from "@testing-library/react";

// Regression tests for UI00 P0-1 / P0-2: pages must read request_decision/response_decision/reason_codes, not decision/reason/final_action.
const denyEvent = {
  event_id: "evt-deny", flow_id: "f1", timestamp: "2026-11-29T07:09:36.422960Z", canonical_host: "blocked.target.local", http_method: "POST",
  request_decision: "DENY", response_decision: null, execution_outcome: "BLOCKED_BEFORE_UPSTREAM", inspection_coverage: "INSPECTED",
  categories: ["SECRET_EXFILTRATION"], reason_codes: ["DENY_SECRET_EXPOSURE_OUTBOUND"], matched_rule_ids: ["SEC_AWS_ACCESS_KEY"], evidence_ids: [],
  model_invoked: false, cache_hit: false, latency_ms: 1.15, safe_resolution: "Blocked by deterministic policy before upstream forwarding.",
};
const allowEvent = { ...denyEvent, event_id: "evt-allow", canonical_host: "target.local", http_method: "GET", request_decision: "ALLOW", response_decision: "ALLOW", execution_outcome: "DELIVERED_TO_CLIENT", categories: [], reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"], matched_rule_ids: [], safe_resolution: "Allowed by deterministic policy." };

vi.mock("../api", () => ({
  api: {
    activity: vi.fn(async () => ({ events: [denyEvent, allowEvent], count: 2 })),
    traces: vi.fn(async () => ({ traces: [] })),
    eventDetail: vi.fn(async (id: string) => ({ event: id === "evt-deny" ? denyEvent : allowEvent, trace: null })),
    traceDetail: vi.fn(async () => null),
    knowledgeHealth: vi.fn(async () => ({ knowledge_revision: 329, active_evidence_count: 167, entity_count: 309, e5_status: "ready" })),
    modelMetrics: vi.fn(async () => ({})),
    agents: vi.fn(async () => ({ agents: [] })),
    runtimeSupervisor: vi.fn(async () => null),
    toolPassports: vi.fn(async () => ({ passports: [] })),
    governanceApprovals: vi.fn(async () => ({ approvals: [] })),
  },
}));

import InvestigationPage from "./InvestigationPage";
import PlatformControlPage from "./PlatformControlPage";

afterEach(() => cleanup());

describe("Investigation data binding (P0-1)", () => {
  it("shows DENY and the real reason codes for a blocked request, not UNKNOWN", async () => {
    render(<InvestigationPage initialEventId="evt-deny" onNavigateGraph={() => {}} />);
    await waitFor(() => expect(screen.getByText(/Blocked by deterministic policy before upstream forwarding\./)).toBeTruthy());
    expect(screen.getAllByText("DENY").length).toBeGreaterThan(0);
    expect(screen.queryByText("UNKNOWN")).toBeNull();
    expect(screen.getByText(/DENY_SECRET_EXPOSURE_OUTBOUND/)).toBeTruthy();
    expect(screen.getByText(/SEC_AWS_ACCESS_KEY/)).toBeTruthy();
    expect(screen.getByText(/Next step: Blocked before upstream transmission/)).toBeTruthy();
    expect(screen.queryByText(/No explicit block reason recorded/)).toBeNull();
  });
  it("shows ALLOW with its direction instead of an empty field", async () => {
    render(<InvestigationPage initialEventId="evt-allow" onNavigateGraph={() => {}} />);
    await waitFor(() => expect(screen.getByText(/Allowed by deterministic policy\./)).toBeTruthy());
    expect(screen.getAllByText("ALLOW").length).toBeGreaterThan(0);
    expect(screen.getByText(/GET · RESPONSE ·/)).toBeTruthy();
  });
});

describe("Platform surface feed data binding (P0-2)", () => {
  it("shows the effective decision for proxy events instead of UNKNOWN", async () => {
    render(<PlatformControlPage />);
    await waitFor(() => expect(screen.getByText(/Unified Surface Event Feed \(2 recent\)/)).toBeTruthy());
    const feed = screen.getByText(/Unified Surface Event Feed/).closest("div")!.parentElement as HTMLElement; // scope: other cards may show UNKNOWN legitimately
    expect(within(feed).getByText("DENY")).toBeTruthy();
    expect(within(feed).getByText("ALLOW")).toBeTruthy();
    expect(within(feed).queryByText("UNKNOWN")).toBeNull();
  });
});
