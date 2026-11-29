// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import React from "react";
import { render, screen, cleanup, within, fireEvent } from "@testing-library/react";

vi.mock("../../api", () => ({ api: { inbox: vi.fn(), inboxReview: vi.fn(), submitFeedback: vi.fn() } }));
import { api } from "../../api";
import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import type { Locale } from "../types";
import "./strings";
import InboxA from "./InboxA";

const A = api as any; const iso = (off: number) => new Date(Date.now() - off).toISOString();
const mk = (id: string, scope: string, decision: string, code: string, outcome: string, epistemic: string, off: number, review = "pending-review") => ({ case_id: id, destination_scope: scope, flow_ids: ["a", "b"], timeline: [{ timestamp: iso(off), flow_id: "a", method: "GET", request_decision: decision, response_decision: null, outcome, reasons: [code] }], verified_evidence_ids: [], findings: [code], execution_outcomes: [outcome], policy_version: "0.1.0", trust_context: "HIGH_CONCERN", epistemic_label: epistemic, review_status: review, safe_next_step: "Review the destination." });
const CASES = [
  mk("c-new-allow", "newest.local", "ALLOW", "ALLOW_DETERMINISTIC_CLEAN", "FORWARDED", "OBSERVATION", 10e3),
  mk("c-warn", "held.local", "WARN", "WARN_FLAG_OVERSIZED_PAYLOAD", "HELD_WARN", "SUSPICION", 60e3),
  mk("c-old-deny", "oldest.local", "DENY", "DENY_HOST_DENYLISTED", "BLOCKED_BEFORE_UPSTREAM", "POLICY_VIOLATION", 3600e3),
];
const nav = vi.fn();
function wrap(locale: Locale = "en", caseId?: string) { return render(<V3Context.Provider value={{ locale, preset: "personal", proto: "A", navigate: () => {} }}><ToastHost><InboxA navigate={nav} preset="personal" locale={locale} caseId={caseId} /></ToastHost></V3Context.Provider>); }
beforeEach(() => { vi.clearAllMocks(); A.inbox.mockResolvedValue({ cases: CASES, count: CASES.length }); A.inboxReview.mockResolvedValue({ ok: true }); A.submitFeedback.mockResolvedValue({ ok: true }); });
afterEach(() => cleanup());
const firstColumn = () => screen.getAllByRole("row").slice(1).map((r) => (within(r).getAllByRole("cell")[1].querySelector("button")!.textContent));

describe("Security Inbox (worker B): triage table separates decision, assessment, outcome and review", () => {
  it("has one column per question and a row shows decision badge, assessment label, plain reason, outcome text and review state separately", async () => {
    wrap(); await screen.findByText("oldest.local");
    for (const h of ["Policy decision", "Destination · risk assessment", "Why", "What happened to the traffic", "Events", "Last seen", "Review"]) expect(screen.getByRole("columnheader", { name: h })).toBeTruthy();
    const row = screen.getByText("oldest.local").closest("tr")!; const cells = within(row).getAllByRole("cell");
    expect(cells[0].textContent).toContain("Blocked");                       // policy decision
    expect(cells[1].textContent).toContain("Policy violation");              // risk assessment (epistemic label), not a decision
    expect(cells[2].textContent).toContain("Destination is on the blocklist");
    expect(cells[3].textContent).toContain("Stopped before sending");        // dispatch outcome, separate from the decision
    expect(cells[6].textContent).toContain("To review");
  });
  it("sorts by last seen by default and by severity on request (DENY before WARN before ALLOW regardless of recency)", async () => {
    wrap(); await screen.findByText("oldest.local"); expect(firstColumn()).toEqual(["newest.local", "held.local", "oldest.local"]);
    fireEvent.change(screen.getByLabelText("Sort by"), { target: { value: "severity" } }); expect(firstColumn()).toEqual(["oldest.local", "held.local", "newest.local"]);
  });
  it("designs the empty state per tab and keeps the 'policy is unchanged' promise visible", async () => {
    A.inbox.mockResolvedValue({ cases: [], count: 0 }); wrap(); expect(await screen.findByText("Nothing is waiting for review.")).toBeTruthy(); expect(screen.getAllByText(/does not change policy/).length).toBeGreaterThanOrEqual(2);   // page description + empty state
    fireEvent.click(screen.getByRole("tab", { name: /Resolved/ })); expect(screen.getByText("No resolved cases yet.")).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: /Dismissed/ })); expect(screen.getByText("No dismissed cases.")).toBeTruthy();
  });
  it("drawer: at-a-glance separates observed / assessment / decision / dispatch / review and says the blocked traffic never reached the destination", async () => {
    wrap("en", "c-old-deny"); const dlg = await screen.findByRole("dialog"); const glance = within(dlg).getByRole("heading", { name: "At a glance" }).closest("section")!;
    expect(glance.textContent).toContain("2 event(s)"); expect(glance.textContent).toContain("Policy violation"); expect(glance.textContent).toContain("Broke a policy rule; this does not prove malicious intent.");
    expect(glance.textContent).toContain("Stopped before sending"); expect(glance.textContent).toContain("Stopped before reaching the destination."); expect(glance.textContent).toContain("To review");
    for (const h of ["What happened", "Why", "Evidence", "Policy", "Suggested next step"]) expect(within(dlg).getAllByText(new RegExp(h)).length).toBeGreaterThan(0);
  });
  it("renders the table headers and empty state in Vietnamese", async () => {
    wrap("vi"); await screen.findByText("oldest.local"); expect(screen.getByRole("columnheader", { name: "Quyết định chính sách" })).toBeTruthy(); expect(screen.getByRole("columnheader", { name: "Điều gì đã xảy ra với lưu lượng" })).toBeTruthy();
    cleanup(); A.inbox.mockResolvedValue({ cases: [], count: 0 }); wrap("vi"); expect(await screen.findByText("Không có gì đang chờ xem xét.")).toBeTruthy();
  });
});
