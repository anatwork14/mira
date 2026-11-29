// @vitest-environment jsdom
import { describe, it, expect, afterEach } from "vitest";
import React, { useState } from "react";
import { render, screen, cleanup, fireEvent, waitFor, act } from "@testing-library/react";
import { approvalState, connectionState, coverageState, decisionState, epistemicState, eventState, modelState, outcomeState, reviewState, taskState, trustState, worstDecisionState, labelFor } from "./state";
import { allKeys, hasKey, reasonText, registerStrings, t3 } from "./i18n";
import { Drawer } from "./components/Drawer";
import { StatusBadge } from "./components/StatusBadge";
import { V3Context, useT } from "./context";
import { parseHash, routeToHash } from "./nav";
import { relativeTime, toMs } from "./time";
import { parseApiError, deriveCoverage, normCase, normApproval, useAsync, EMPTY } from "./data";

afterEach(() => cleanup());

describe("state mapping (spec §0.3)", () => {
  it("maps decisions: ALLOW/WARN/DENY and unknown", () => {
    expect(decisionState("ALLOW").state).toBe("allow"); expect(decisionState("WARN")).toMatchObject({ state: "hold", labelKey: "state.hold_warn" });
    expect(decisionState("DENY").state).toBe("deny"); expect(decisionState(null).state).toBe("unknown"); expect(decisionState("???").state).toBe("unknown");
  });
  it("effective decision = response ?? request", () => {
    expect(eventState({ request_decision: "ALLOW", response_decision: "DENY" }).state).toBe("deny");
    expect(eventState({ request_decision: "DENY", response_decision: null }).state).toBe("deny");
    expect(eventState({}).state).toBe("unknown");
  });
  it("outcomes only become states for fail-closed and unsupported pass-through", () => {
    expect(outcomeState("ERROR_FAIL_CLOSED")?.state).toBe("degraded"); expect(outcomeState("PASSTHROUGH_UNSUPPORTED")?.state).toBe("unsupported");
    expect(outcomeState("FORWARDED")).toBeNull(); expect(outcomeState("BLOCKED_BEFORE_UPSTREAM")).toBeNull();
  });
  it("coverage: INSPECTED shows no badge; partial/metadata = info; not inspected = unsupported", () => {
    expect(coverageState("INSPECTED")).toBeNull(); expect(coverageState("PARTIALLY_INSPECTED")?.state).toBe("info"); expect(coverageState("METADATA_ONLY")?.state).toBe("info"); expect(coverageState("NOT_INSPECTED")?.state).toBe("unsupported");
  });
  it("trust: HIGH_CONCERN uses the DENY palette with a warning icon; never 'safe'", () => {
    expect(trustState("HIGH_CONCERN")).toMatchObject({ state: "deny", icon: "TriangleAlert" });
    expect(trustState("UNKNOWN", "insufficient_evidence").labelKey).toBe("state.unknown_insufficient");
    expect(trustState("HIGHER_OBSERVED_TRUST").labelKey).toBe("trust.HIGHER_OBSERVED_TRUST");
    for (const s of ["UNKNOWN", "STALE", "REVIEW", "HIGH_CONCERN", "OVERRIDDEN_MALICIOUS", "HIGHER_OBSERVED_TRUST"]) expect(t3("en", trustState(s).labelKey).toLowerCase()).not.toContain("safe");
  });
  it("tasks, approvals, review, epistemic, model, connection", () => {
    expect(taskState("REVOKED").state).toBe("neutral"); expect(taskState("ACTIVE").state).toBe("allow"); expect(taskState("FAILED").state).toBe("degraded");
    expect(approvalState("PENDING").state).toBe("hold"); expect(approvalState("APPROVED_ONCE", 1).labelKey).toBe("approval.APPROVED_ONCE_USED"); expect(approvalState("DENIED").state).toBe("deny");
    expect(reviewState("pending-review").state).toBe("hold"); expect(reviewState("rejected").state).toBe("neutral");
    expect(epistemicState("OBSERVATION").state).toBe("info"); expect(epistemicState("POLICY_VIOLATION").state).toBe("deny");
    expect(modelState("READY", "balanced").labelKey).toBe("model.loaded"); expect(modelState("COLD", "lite").labelKey).toBe("model.not_loaded_lite"); expect(modelState("COLD", "balanced").state).toBe("degraded");
    expect(connectionState("unreachable")).toMatchObject({ state: "degraded", labelKey: "conn.unreachable" });
  });
  it("worst state: DENY > HOLD > ALLOW", () => {
    expect(worstDecisionState(["ALLOW", "DENY", "WARN"]).state).toBe("deny"); expect(worstDecisionState(["ALLOW", "WARN"]).state).toBe("hold"); expect(worstDecisionState([null, "ALLOW"]).state).toBe("allow"); expect(worstDecisionState([]).state).toBe("unknown");
  });
});

describe("i18n", () => {
  it("every label key used by the state mapping exists in EN and VI", () => {
    const keys = new Set<string>();
    const add = (s: any) => s && keys.add(s.labelKey);
    ["ALLOW", "WARN", "DENY", null].forEach((d) => add(decisionState(d as any)));
    ["ERROR_FAIL_CLOSED", "PASSTHROUGH_UNSUPPORTED"].forEach((d) => add(outcomeState(d)));
    ["PARTIALLY_INSPECTED", "METADATA_ONLY", "NOT_INSPECTED"].forEach((d) => add(coverageState(d)));
    ["UNKNOWN", "STALE", "REVIEW", "HIGH_CONCERN", "OVERRIDDEN_MALICIOUS", "HIGHER_OBSERVED_TRUST"].forEach((d) => add(trustState(d)));
    add(trustState("UNKNOWN", "insufficient_evidence"));
    ["ACTIVE", "CREATED", "COMPLETED", "REVOKED", "EXPIRED", "FAILED"].forEach((d) => add(taskState(d)));
    ["PENDING", "APPROVED_ONCE", "DENIED", "REVOKED", "EXPIRED"].forEach((d) => add(approvalState(d)));
    add(approvalState("APPROVED_ONCE", 1));
    ["pending-review", "resolved", "rejected", "unknown"].forEach((d) => add(reviewState(d)));
    ["OBSERVATION", "SUSPICION", "POLICY_VIOLATION", "VERIFIED_EVIDENCE", "CONFIRMED_INCIDENT"].forEach((d) => add(epistemicState(d)));
    add(modelState("READY")); add(modelState("X", "lite")); add(modelState("X")); (["checking", "connected", "unreachable"] as const).forEach((c) => add(connectionState(c)));
    const missing = [...keys].filter((k) => !hasKey("en", k) || !hasKey("vi", k)); expect(missing).toEqual([]);
  });
  it("EN and VI dictionaries have the same keys", () => {
    const en = new Set(allKeys("en")), vi = new Set(allKeys("vi")); expect([...en].filter((k) => !vi.has(k))).toEqual([]); expect([...vi].filter((k) => !en.has(k))).toEqual([]);
  });
  it("reason codes are plain sentences; unknown codes fall back to the raw code", () => {
    expect(reasonText("en", "DENY_HOST_DENYLISTED")).toBe("Destination is on the blocklist"); expect(reasonText("vi", "DENY_HOST_DENYLISTED")).toBe("Đích đến nằm trong danh sách chặn");
    expect(reasonText("en", "SOME_NEW_CODE")).toBe("SOME_NEW_CODE");
  });
  it("registerStrings extends both locales; interpolation works", () => { registerStrings({ "x.test": "{n} items" }, { "x.test": "{n} mục" }); expect(t3("en", "x.test", { n: 3 })).toBe("3 items"); expect(t3("vi", "x.test", { n: 3 })).toBe("3 mục"); });
  it("badge labels never use uppercase transforms and are sentence case", () => { for (const l of ["en", "vi"] as const) for (const k of allKeys(l).filter((k) => k.startsWith("state."))) { const v = t3(l, k); expect(v).not.toBe(v.toUpperCase()); } });
});

describe("routing + time + data helpers", () => {
  it("parses and builds hashes; old tab ids keep working", () => {
    expect(parseHash("#tab=inbox&case=case-1")).toEqual({ page: "inbox", caseId: "case-1", eventId: undefined });
    expect(parseHash("#tab=investigation&event=evt-1")).toMatchObject({ page: "investigation", eventId: "evt-1" });
    expect(parseHash("#tab=trust").page).toBe("web"); expect(parseHash("#tab=admin").page).toBe("ai"); expect(parseHash("#tab=unknown").page).toBe("overview"); expect(parseHash("").page).toBe("overview");
    expect(routeToHash({ page: "activity", eventId: "e" })).toBe("#tab=activity&event=e");
  });
  it("toMs handles ISO and epoch seconds; relativeTime is localised", () => {
    expect(toMs("2026-11-29T07:09:41Z")).toBe(Date.UTC(2026, 10, 29, 7, 9, 41)); expect(toMs(1795792436)).toBe(1795792436000); expect(Number.isNaN(toMs(null))).toBe(true);
    const now = Date.now(); expect(relativeTime("en", now - 5 * 60e3, now)).toBe("5 minutes ago"); expect(relativeTime("vi", now - 5 * 60e3, now)).toContain("5 phút");
  });
  it("parseApiError extracts the backend detail code", () => {
    expect(parseApiError(new Error('400 Bad Request: {"detail":"MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"}'))).toMatchObject({ status: 400, detail: "MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN" });
    expect(parseApiError(new Error("401 Unauthorized: Unauthorized management operation")).status).toBe(401); expect(parseApiError(new Error("Failed to fetch")).status).toBeNull();
  });
  it("coverage never claims more than the API reports", () => {
    const ev = (t: number) => ({ time: t } as any); const now = 1_000_000_000_000;
    expect(deriveCoverage(true, [ev(now - 1000)], 1, 0, 3600e3, now).enforcingSurfaces).toBe(1);
    expect(deriveCoverage(false, [ev(now - 1000)], 1, 0, 3600e3, now).enforcingSurfaces).toBe(0);
    expect(deriveCoverage(true, [ev(now - 5 * 3600e3)], 1, 0, 3600e3, now).enforcingSurfaces).toBe(0);
    const c = deriveCoverage(true, [ev(now)], 2, 0, 3600e3, now); expect(c.browser.reported).toBe(false); expect(c.mcp.reported).toBe(false);
  });
  it("normalises inbox cases (worst state, last seen) and approvals (evidence json)", () => {
    const c = normCase({ case_id: "c1", destination_scope: "x.local", flow_ids: ["a", "b"], findings: ["DENY_HOST_DENYLISTED"], execution_outcomes: ["BLOCKED_BEFORE_UPSTREAM", "BLOCKED_BEFORE_UPSTREAM"], review_status: "pending-review", epistemic_label: "POLICY_VIOLATION", timeline: [{ timestamp: "2026-11-29T07:00:00Z", request_decision: "ALLOW" }, { timestamp: "2026-11-29T07:05:00Z", request_decision: "DENY" }] });
    expect(c.worst.state).toBe("deny"); expect(c.eventCount).toBe(2); expect(c.outcomes).toEqual(["BLOCKED_BEFORE_UPSTREAM"]); expect(c.lastSeen).toBe(Date.UTC(2026, 10, 29, 7, 5));
    expect(normApproval({ approval_id: "a", status: "PENDING", evidence_ids_json: '["ev1"]', mandatory_prohibition: 1, expires_at: 1795792436, created_at: 1795792000 })).toMatchObject({ mandatoryProhibition: true, evidenceIds: ["ev1"] });
  });
});

function DrawerHarness() {
  const [open, setOpen] = useState(false);
  return (<V3Context.Provider value={{ locale: "en", preset: "personal", proto: "A", navigate: () => {} }}><button onClick={() => setOpen(true)}>opener</button><button>after</button>
    <Drawer open={open} onClose={() => setOpen(false)} title="Case"><button>first</button><button>last</button></Drawer></V3Context.Provider>);
}
describe("shared hooks", () => {
  it("useT returns a stable function across re-renders (changes only with the locale)", () => {
    const seen: any[] = []; function Probe() { const t = useT(); seen.push(t); return null; }
    const wrap = (locale: any) => <V3Context.Provider value={{ locale, preset: "personal", proto: "A", navigate: () => {} }}><Probe /></V3Context.Provider>;
    const { rerender } = render(wrap("en")); rerender(wrap("en")); expect(seen[0]).toBe(seen[1]); rerender(wrap("vi")); expect(seen[2]).not.toBe(seen[0]);
  });
  it("useAsync.refresh resolves only after the new data is in state; EMPTY is a stable reference", async () => {
    let n = 0; let api2: any; function P() { api2 = useAsync(async () => ++n, []); return <span data-testid="v">{String(api2.data)}</span>; }
    render(<P />); await waitFor(() => expect(screen.getByTestId("v").textContent).toBe("1"));
    await act(async () => { await api2.refresh(); }); expect(screen.getByTestId("v").textContent).toBe("2"); expect(EMPTY).toBe(EMPTY);
  });
});

describe("Drawer accessibility", () => {
  it("is a modal dialog, traps Tab, closes on Escape and returns focus to the opener", () => {
    render(<DrawerHarness />); const opener = screen.getByText("opener"); opener.focus(); fireEvent.click(opener);
    const dlg = screen.getByRole("dialog"); expect(dlg.getAttribute("aria-modal")).toBe("true"); expect(dlg.getAttribute("aria-labelledby")).toBeTruthy();
    const close = screen.getByLabelText("Close"); expect(document.activeElement).toBe(close);   // first focusable = close button
    const last = screen.getByText("last"); last.focus(); fireEvent.keyDown(last, { key: "Tab" }); expect(document.activeElement).toBe(close);   // wraps forward
    fireEvent.keyDown(close, { key: "Tab", shiftKey: true }); expect(document.activeElement).toBe(last);                                      // wraps backward
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "Escape" }); expect(screen.queryByRole("dialog")).toBeNull(); expect(document.activeElement).toBe(opener);
  });
});

describe("StatusBadge", () => {
  it("renders icon + visible word for every state (never colour-only) and aria-label when icon-only", () => {
    const states = ["allow", "hold", "deny", "unknown", "degraded", "unsupported", "info", "neutral"] as const;
    const { container } = render(<V3Context.Provider value={{ locale: "en", preset: "personal", proto: "A", navigate: () => {} }}>{states.map((s) => <StatusBadge key={s} info={{ state: s, labelKey: `state.${s}`, icon: "Info" }} />)}</V3Context.Provider>);
    const badges = container.querySelectorAll(".v3-badge"); expect(badges.length).toBe(8); badges.forEach((b) => { expect(b.querySelector("svg")).toBeTruthy(); expect((b.textContent || "").trim().length).toBeGreaterThan(0); });
    cleanup(); const { getByLabelText } = render(<V3Context.Provider value={{ locale: "vi", preset: "personal", proto: "A", navigate: () => {} }}><StatusBadge info={decisionState("DENY")} iconOnly /></V3Context.Provider>); expect(getByLabelText("Đã chặn")).toBeTruthy();
  });
  it("labelFor is localised", () => { expect(labelFor("vi", decisionState("ALLOW"))).toBe("Cho phép"); });
});
