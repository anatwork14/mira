// @vitest-environment jsdom
import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import React from "react";
import { render, screen, cleanup, waitFor, within, fireEvent, act } from "@testing-library/react";

const api = vi.hoisted(() => ({
  health: vi.fn(), overview: vi.fn(), knowledgeHealth: vi.fn(), runtimeSupervisor: vi.fn(), activity: vi.fn(), inbox: vi.fn(), inboxReview: vi.fn(), submitFeedback: vi.fn(),
  governanceApprovals: vi.fn(), decideApproval: vi.fn(), toolPassports: vi.fn(), agents: vi.fn(), tasks: vi.fn(), revokeTask: vi.fn(), eventDetail: vi.fn(),
}));
vi.mock("../../api", () => ({ api }));

import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import { hasKey, allKeys } from "../i18n";
import OverviewB from "./OverviewB";
import InboxB from "./InboxB";
import InvestigationB from "./InvestigationB";
import AiConnectionsB from "./AiConnectionsB";
import EventInspector from "./EventInspector";
import ShellB from "./Shell";
import type { Locale, PresetId, Route } from "../types";

const NOW = Date.now(); const iso = (msAgo: number) => new Date(NOW - msAgo).toISOString();
const ev = (id: string, o: any = {}) => ({ event_id: id, flow_id: `f-${id}`, timestamp: iso(60_000), canonical_host: `${id}.local`, http_method: "GET", request_decision: "ALLOW", response_decision: null, execution_outcome: "FORWARDED", inspection_coverage: "INSPECTED", categories: [], reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"], matched_rule_ids: [], evidence_ids: [], model_invoked: false, model_version: "none", cache_hit: false, latency_ms: 1.5, safe_resolution: "Allowed by deterministic policy.", ...o });
const kase = (id: string, scope: string, o: any = {}) => ({ case_id: id, destination_scope: scope, flow_ids: ["a", "b"], timeline: [{ timestamp: iso(120_000), flow_id: "a", method: "GET", request_decision: "DENY", response_decision: null, outcome: "BLOCKED_BEFORE_UPSTREAM", reasons: ["DENY_HOST_DENYLISTED"] }], verified_evidence_ids: [], findings: ["DENY_HOST_DENYLISTED"], execution_outcomes: ["BLOCKED_BEFORE_UPSTREAM"], policy_version: "0.1.0", trust_context: "HIGH_CONCERN", epistemic_label: "POLICY_VIOLATION", review_status: "pending-review", safe_next_step: "Blocked before sending.", ...o });
const appr = (id: string, o: any = {}) => ({ approval_id: id, action_digest: `digest-${id}`, principal_id: "agent-live", task_id: "task-gw-1", tool_id: `tool.${id}`, tool_revision: "1.0.0", resource_scope: "doc://x", destination: "docs.local", data_classification: "INTERNAL", expected_side_effect: "none", applicable_policy: "policy-x", evidence_ids_json: "[]", mandatory_prohibition: 0, status: "PENDING", expires_at: NOW / 1000 + 3600, consumed: 0, created_at: NOW / 1000 - 60, ...o });

function defaults() {
  Object.values(api).forEach((f) => f.mockReset());
  api.health.mockResolvedValue({ status: "ok" });
  api.overview.mockResolvedValue({ metrics: { observed_flows: 288, forwarded_requests: 123, blocked_requests: 24, withheld_responses: 8, warn_count: 6, unsupported_count: 0, model_invocations: 0, p50_latency_ms: 1.25, p95_latency_ms: 14.37 }, derived: {} });
  api.knowledgeHealth.mockResolvedValue({ knowledge_revision: 329, active_evidence_count: 167, e5_status: "ready" });
  api.runtimeSupervisor.mockResolvedValue({ profile: "balanced", models: { qwen: { state: "READY" }, e5: { state: "READY" } } });
  api.activity.mockResolvedValue({ events: [ev("e1"), ev("e2", { request_decision: "DENY", execution_outcome: "BLOCKED_BEFORE_UPSTREAM", reason_codes: ["DENY_HOST_DENYLISTED"] })] });
  api.inbox.mockResolvedValue({ cases: [kase("c1", "a.local"), kase("c2", "b.local")] });
  api.inboxReview.mockResolvedValue({ ok: true }); api.submitFeedback.mockResolvedValue({ ok: true });
  api.governanceApprovals.mockResolvedValue({ approvals: [appr("p1"), appr("p2", { mandatory_prohibition: 1 }), appr("a1", { status: "APPROVED_ONCE" })] });
  api.decideApproval.mockResolvedValue({ ok: true });
  api.toolPassports.mockResolvedValue({ passports: [{ publisher_provenance: "verified:mira-lab", server_identity: "synth", package_integrity: "local-binary", tool_schema_integrity: "sha256:verified", reviewed_capabilities: ["read"], known_side_effects: [], vulnerability_evidence: [], evidence_coverage: "SUFFICIENT", task_authorization: "task-gw-1", current_tool_revision: "1.0.0", schema_drift_detected: false }] });
  api.agents.mockResolvedValue({ agents: [] }); api.tasks.mockResolvedValue({ tasks: [] });
  api.eventDetail.mockImplementation(async (id: string) => ({ event: ev(id), trace: null }));
}
beforeEach(defaults); afterEach(() => cleanup());

function wrap(ui: React.ReactElement, o: { locale?: Locale; preset?: PresetId; navigate?: (r: Route) => void } = {}) {
  const ctx = { locale: o.locale ?? "en", preset: o.preset ?? "developer", proto: "B" as const, navigate: o.navigate ?? (() => {}) };
  return <V3Context.Provider value={ctx}><ToastHost>{ui}</ToastHost></V3Context.Provider>;
}
const common = (o: { locale?: Locale; preset?: PresetId; navigate?: (r: Route) => void } = {}) => ({ navigate: o.navigate ?? (() => {}), preset: o.preset ?? ("developer" as PresetId), locale: o.locale ?? ("en" as Locale) });

describe("Overview (coverage honesty)", () => {
  it("reports Proxy Guard only from health + recent events; Browser Guard and MCP are 'Not reported to the Hub'; no reassurance", async () => {
    render(wrap(<OverviewB {...common()} />));
    await screen.findByText("Coverage matrix");
    const row = (name: string) => screen.getByText(name, { selector: "th" }).closest("tr")!;
    await waitFor(() => expect(within(row("Proxy Guard")).getByText("Enforcing")).toBeTruthy());
    expect(within(row("Browser Guard")).getByText("Not reported to the Hub")).toBeTruthy();
    expect(within(row("MCP Gateway")).getByText("Not reported to the Hub")).toBeTruthy();
    expect(within(row("MCP Gateway")).getByText(/sample data/i)).toBeTruthy();
    expect(within(row("Not covered")).getByText(/remote MCP servers/)).toBeTruthy();
    expect(screen.getByText("Knowledge", { selector: "th" })).toBeTruthy(); expect(screen.getByText("AI models", { selector: "th" })).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/\bsafe\b|all clear|fully protected/i);
    expect(api.overview).toHaveBeenCalled();
  });
  it("does not claim enforcement when MIRA Core is unreachable or there are no recent decisions", async () => {
    api.health.mockRejectedValue(new Error("Failed to fetch"));
    render(wrap(<OverviewB {...common()} />)); await screen.findByText("Coverage matrix");
    const proxy = screen.getByText("Proxy Guard", { selector: "th" }).closest("tr")!;
    await waitFor(() => expect(within(proxy).getByText("Cannot reach MIRA Core")).toBeTruthy()); expect(within(proxy).queryByText("Enforcing")).toBeNull();
    cleanup(); defaults(); api.activity.mockResolvedValue({ events: [ev("old", { timestamp: iso(5 * 86400e3) })] });
    render(wrap(<OverviewB {...common()} />)); await screen.findByText("Coverage matrix");
    const proxy2 = screen.getByText("Proxy Guard", { selector: "th" }).closest("tr")!;
    await waitFor(() => expect(within(proxy2).queryByText("Enforcing")).toBeNull()); expect(within(proxy2).getByText(/No decisions in the last 24 h/)).toBeTruthy();
  });
  it("shows counters as 'Not reported' when /api/overview fails, never zeros", async () => {
    api.overview.mockRejectedValue(new Error("500")); render(wrap(<OverviewB {...common()} />)); await screen.findByText("Counters");
    await waitFor(() => expect(screen.getAllByText("Not reported to the Hub").length).toBeGreaterThan(2));
  });
  it("Source column is hidden in the Personal preset and shown otherwise", async () => {
    const { unmount } = render(wrap(<OverviewB {...common({ preset: "personal" })} />)); await screen.findByText("Coverage matrix"); expect(screen.queryByRole("columnheader", { name: "Source" })).toBeNull(); unmount();
    render(wrap(<OverviewB {...common({ preset: "developer" })} />)); await screen.findByText("Coverage matrix"); expect(screen.getByRole("columnheader", { name: "Source" })).toBeTruthy();
  });
  it("needs-attention buttons count real inbox cases and pending approvals and navigate", async () => {
    const nav = vi.fn(); render(wrap(<OverviewB {...common({ navigate: nav })} />, { navigate: nav }));
    const review = await screen.findByRole("button", { name: /to review/ }); await waitFor(() => expect(review.textContent).toContain("2"));
    fireEvent.click(review); expect(nav).toHaveBeenCalledWith({ page: "inbox" });
    const waiting = screen.getByRole("button", { name: /approvals waiting/ }); expect(waiting.textContent).toContain("2"); fireEvent.click(waiting); expect(nav).toHaveBeenCalledWith({ page: "ai" });
  });
});

describe("Security Inbox", () => {
  it("bulk 'Mark resolved' sends the real status per case and lists partial failures", async () => {
    api.inboxReview.mockImplementation(async (id: string) => { if (id === "c2") throw new Error("500 boom"); return { ok: true }; });
    render(wrap(<InboxB {...common()} />));
    const c1 = await screen.findByLabelText("Select a.local"); expect(c1.isConnected).toBe(true); fireEvent.click(c1); fireEvent.click(screen.getByLabelText("Select b.local"));
    expect(screen.getByText("2 selected")).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Mark resolved" })); });
    await waitFor(() => expect(api.inboxReview).toHaveBeenCalledTimes(2));
    expect(api.inboxReview).toHaveBeenCalledWith("c1", "resolved"); expect(api.inboxReview).toHaveBeenCalledWith("c2", "resolved");
    const alert = await screen.findByRole("alert"); expect(alert.textContent).toContain("1 case(s) could not be updated"); expect(alert.textContent).toContain("b.local");
  });
  it("R / O keys send resolved / pending-review; F opens the dismiss dialog and sends a FALSE_POSITIVE feedback then 'rejected'", async () => {
    const { emitBKey } = await import("./common");
    render(wrap(<InboxB {...common()} caseId="c1" />)); await screen.findByRole("complementary", { name: "Case inspector" });
    act(() => emitBKey("r")); await waitFor(() => expect(api.inboxReview).toHaveBeenCalledWith("c1", "resolved"));
    act(() => emitBKey("o")); await waitFor(() => expect(api.inboxReview).toHaveBeenCalledWith("c1", "pending-review"));
    act(() => emitBKey("f")); const dlg = await screen.findByRole("dialog", { name: "Dismiss as false positive" });
    await act(async () => { fireEvent.click(within(dlg).getByRole("button", { name: "Dismiss" })); });
    await waitFor(() => expect(api.submitFeedback).toHaveBeenCalledWith({ feedback_type: "FALSE_POSITIVE", target_scope: "a.local", reason: "Dismissed from the Hub Security Inbox", entity_id: "c1" }));
    await waitFor(() => expect(api.inboxReview).toHaveBeenCalledWith("c1", "rejected"));
  });
  it("only real ReviewStatus values are ever sent", async () => {
    const { emitBKey } = await import("./common"); render(wrap(<InboxB {...common()} caseId="c1" />)); await screen.findByRole("complementary", { name: "Case inspector" });
    act(() => emitBKey("r")); act(() => emitBKey("o")); await waitFor(() => expect(api.inboxReview).toHaveBeenCalledTimes(2));
    for (const c of api.inboxReview.mock.calls) expect(["pending-review", "resolved", "rejected"]).toContain(c[1]);
  });
  it("inspector shows timeline with mapped reasons, evidence empty sentence and the next step", async () => {
    render(wrap(<InboxB {...common()} caseId="c1" />)); const insp = await screen.findByRole("complementary", { name: "Case inspector" });
    expect(within(insp).getByText("Destination is on the blocklist")).toBeTruthy();
    fireEvent.click(within(insp).getByRole("tab", { name: "Evidence" })); expect(within(insp).getByText(/No verified evidence attached/)).toBeTruthy();
    fireEvent.click(within(insp).getByRole("tab", { name: "Next step" })); expect(within(insp).getByText("Blocked before sending.")).toBeTruthy();
  });
  it("paginates at 50 rows", async () => {
    api.inbox.mockResolvedValue({ cases: Array.from({ length: 120 }, (_, i) => kase(`c${i}`, `h${i}.local`)) });
    render(wrap(<InboxB {...common()} />)); await screen.findByLabelText("Select h0.local");
    expect(screen.getByText("Page 1 of 3")).toBeTruthy(); expect(document.querySelectorAll(".b-inboxtable tbody tr").length).toBe(50);
    fireEvent.click(screen.getByRole("button", { name: "Next" })); expect(screen.getByText("Page 2 of 3")).toBeTruthy();
  });
});

describe("Inbox table stability", () => {
  it("does not enter a render loop while the inbox is still loading (stable data identity)", async () => {
    let release: (v: any) => void = () => {}; api.inbox.mockReturnValue(new Promise((r) => { release = r; }));
    let renders = 0; const Probe = () => { renders++; return null; };
    render(wrap(<><Probe /><InboxB {...common()} /></>));
    await new Promise((r) => setTimeout(r, 150)); expect(renders).toBeLessThan(10);   // Probe is a sibling; a parent loop would blow this up, InboxB's own loop is caught by the test not hanging
    await act(async () => { release({ cases: [kase("c1", "a.local")] }); }); expect(await screen.findByLabelText("Select a.local")).toBeTruthy();
  });
  it("checkbox elements are not remounted by re-renders (keyboard focus is preserved)", async () => {
    render(wrap(<InboxB {...common()} />)); const box = await screen.findByLabelText("Select a.local"); box.focus(); fireEvent.click(box);
    expect(box.isConnected).toBe(true); expect(document.activeElement).toBe(box); expect(screen.getByLabelText("Select a.local")).toBe(box);
  });
});

describe("AI Connections", () => {
  it("mandatory prohibition: banner, no Approve button; other pending approvals can be approved with the admin token header; no 'always' anywhere", async () => {
    render(wrap(<AiConnectionsB {...common()} />));
    fireEvent.click((await screen.findAllByText("tool.p2@1.0.0"))[0]);
    const insp = await screen.findByRole("complementary", { name: "Details" });
    expect(within(insp).getByText(/prohibited by mandatory policy/)).toBeTruthy(); expect(within(insp).queryByRole("button", { name: "Approve once" })).toBeNull(); expect(within(insp).getByRole("button", { name: "Deny" })).toBeTruthy();
    fireEvent.click(screen.getAllByText("tool.p1@1.0.0")[0]);
    const insp2 = await screen.findByRole("complementary", { name: "Details" }); const tok = within(insp2).getByLabelText("Admin token") as HTMLInputElement;
    expect(tok.type).toBe("password"); expect(tok.autocomplete).toBe("off");
    fireEvent.change(tok, { target: { value: "tok123" } });
    await act(async () => { fireEvent.click(within(insp2).getByRole("button", { name: "Approve once" })); });
    expect(api.decideApproval).toHaveBeenCalledWith("p1", "APPROVE_ONCE", "tok123");
    expect(document.body.textContent).not.toMatch(/always/i);
    expect(within(insp2).getByText(/bound by digest/)).toBeTruthy();
  });
  it("shows backend error codes verbatim with a plain sentence; Revoke only for approved-and-unused", async () => {
    api.decideApproval.mockRejectedValue(new Error('400 Bad Request: {"detail":"MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"}'));
    render(wrap(<AiConnectionsB {...common()} />)); fireEvent.click((await screen.findAllByText("tool.p1@1.0.0"))[0]);
    let insp = await screen.findByRole("complementary", { name: "Details" }); await act(async () => { fireEvent.click(within(insp).getByRole("button", { name: "Deny" })); });
    const al = await within(insp).findByRole("alert"); expect(al.textContent).toContain("MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"); expect(al.textContent).toContain("Mandatory prohibitions can never be approved");
    expect(within(insp).queryByRole("button", { name: "Revoke approval" })).toBeNull();
    fireEvent.click(screen.getAllByText("tool.a1@1.0.0")[0]); insp = await screen.findByRole("complementary", { name: "Details" }); expect(within(insp).getByRole("button", { name: "Revoke approval" })).toBeTruthy(); expect(within(insp).queryByRole("button", { name: "Approve once" })).toBeNull();
  });
  it("Tools tab is labelled Sample data and states remote MCP servers are not mediated; task limits say usage is not reported", async () => {
    api.tasks.mockResolvedValue({ tasks: [{ task_id: "t1", agent_id: "ag", objective_summary: "Read docs", allowed_domains: ["docs.local"], allowed_origins: [], allowed_methods: ["GET"], allowed_tools: ["http_fetch"], allowed_actions: ["read"], max_data_class: "INTERNAL", budget: { max_requests: 3 }, expires_at: NOW / 1000 + 600, state: "ACTIVE", delegation_depth: 0, signature_alg: "HMAC-SHA256" }] });
    render(wrap(<AiConnectionsB {...common()} />)); fireEvent.click(await screen.findByRole("tab", { name: "Tools" }));
    expect((await screen.findAllByText("Sample data")).length).toBeGreaterThan(0); expect(screen.getByText(/Remote MCP servers: not mediated/)).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Tasks" })); fireEvent.click(await screen.findByText("Read docs"));
    const insp = await screen.findByRole("complementary", { name: "Details" }); expect(within(insp).getByText(/Limits \(usage not reported to the Hub\)/)).toBeTruthy(); expect(within(insp).getByRole("button", { name: "Revoke task" })).toBeTruthy();
  });
});

describe("Investigation", () => {
  it("shows request and response decisions separately and the Withheld stage", async () => {
    const e = ev("w1", { request_decision: "ALLOW", response_decision: "DENY", execution_outcome: "WITHHELD_FROM_CLIENT", reason_codes: ["DENY_PROMPT_INJECTION_DETECTED"], status_code: 200 });
    api.activity.mockResolvedValue({ events: [e] }); api.eventDetail.mockResolvedValue({ event: e, trace: { total_ms: 1, spans: [{ stage: "deterministic_policy", status: "executed", duration_ms: 0.5 }] } });
    render(wrap(<InvestigationB {...common()} eventId="w1" />));
    const decided = (await screen.findByText("Decided")).closest("li")!;
    const reqRow = within(decided).getByText("Request").closest("div")!; const resRow = within(decided).getByText("Response").closest("div")!;
    expect(within(reqRow).getByText("Allowed")).toBeTruthy(); expect(within(resRow).getByText("Blocked")).toBeTruthy();
    expect(within(decided).getByText("Content looked like a prompt-injection attempt")).toBeTruthy();
    expect(screen.getByText("Withheld", { selector: "h2" })).toBeTruthy(); expect(screen.getByText("Response withheld")).toBeTruthy();
    expect(await screen.findByText("deterministic_policy")).toBeTruthy();
  });
  it("renders a waterfall only when spans exist; otherwise explains why", async () => {
    render(wrap(<InvestigationB {...common()} eventId="e1" />)); expect(await screen.findByText(/No stage trace was recorded/)).toBeTruthy(); expect(document.querySelector(".b-waterfall")).toBeNull();
  });
  it("an event with no response decision says so instead of inventing one", async () => {
    render(wrap(<InvestigationB {...common()} eventId="e1" />)); expect(await screen.findByText("No response-phase decision")).toBeTruthy();
  });
  it("Raw JSON is hidden in the Personal preset and available otherwise", async () => {
    const { unmount } = render(wrap(<EventInspector eventId="e1" onClose={() => {}} />, { preset: "personal" })); await screen.findByRole("tab", { name: "Evidence" }); expect(screen.queryByRole("tab", { name: "Raw event" })).toBeNull(); unmount();
    render(wrap(<EventInspector eventId="e1" onClose={() => {}} />, { preset: "developer" })); fireEvent.click(await screen.findByRole("tab", { name: "Raw event" })); expect(document.querySelector(".b-raw")?.textContent).toContain('"event_id": "e1"');
  });
});

describe("Shell keyboard", () => {
  function Harness({ nav, caseId }: { nav: (r: Route) => void; caseId?: string }) {
    const [lang, setLang] = React.useState<Locale>("en");
    return wrap(
      <ShellB route={{ page: "inbox", caseId }} navigate={nav} preset="developer" setPreset={() => {}} locale={lang} setLocale={setLang} connection="connected" retryConnection={() => {}} proto="B" setProto={() => {}} showProtoSwitch>
        <InboxB navigate={nav} preset="developer" locale={lang} caseId={caseId} />
      </ShellB>, { navigate: nav, locale: lang });
  }
  const press = (key: string, init: KeyboardEventInit = {}) => act(() => { fireEvent.keyDown(document.body, { key, ...init }); });

  it("j/k move the cursor, Enter opens the case, Escape closes it", async () => {
    const nav = vi.fn(); const { rerender } = render(<Harness nav={nav} />);
    await screen.findAllByText("a.local"); press("j");
    await waitFor(() => expect(document.querySelectorAll('.b-caserow[aria-current="true"]').length).toBe(1));
    press("Enter"); expect(nav).toHaveBeenCalledWith({ page: "inbox", caseId: expect.stringMatching(/^c[12]$/) });
    press("j"); press("k");
    rerender(<Harness nav={nav} caseId="c1" />); await screen.findByRole("complementary", { name: "Case inspector" });
    press("Escape"); expect(nav).toHaveBeenCalledWith({ page: "inbox" });
  });
  it("g o / g i / g a navigate; keys are ignored while typing", async () => {
    const nav = vi.fn(); render(<Harness nav={nav} />); await screen.findAllByText("a.local");
    press("g"); press("o"); expect(nav).toHaveBeenLastCalledWith({ page: "overview" }); press("g"); press("a"); expect(nav).toHaveBeenLastCalledWith({ page: "ai" }); press("g"); press("i"); expect(nav).toHaveBeenLastCalledWith({ page: "inbox" });
    nav.mockClear(); const input = screen.getByRole("button", { name: "Search" }); void input;
    const field = document.createElement("input"); document.body.appendChild(field); field.focus();
    act(() => { fireEvent.keyDown(field, { key: "g" }); fireEvent.keyDown(field, { key: "o" }); }); expect(nav).not.toHaveBeenCalled(); field.remove();
  });
  it("? opens the shortcut sheet and [ toggles the list pane", async () => {
    render(<Harness nav={() => {}} />); await screen.findAllByText("a.local");
    press("?"); expect(await screen.findByRole("dialog", { name: "Keyboard shortcuts" })).toBeTruthy(); fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const toggle = screen.getByRole("button", { name: "Show or hide the list pane" }); expect(toggle.getAttribute("aria-pressed")).toBe("true"); press("["); expect(toggle.getAttribute("aria-pressed")).toBe("false");
  });
  it("⌘K palette: input focused, filters pages and recent hosts, arrows + Enter navigate, Escape returns focus to the opener", async () => {
    const nav = vi.fn(); render(<Harness nav={nav} />); await screen.findAllByText("a.local");
    const opener = screen.getByRole("button", { name: "Search" }); opener.focus(); fireEvent.click(opener);
    const input = await screen.findByRole("combobox"); await waitFor(() => expect(document.activeElement).toBe(input));
    await waitFor(() => expect(screen.getByRole("option", { name: /e2\.local/ })).toBeTruthy());           // recent host from /api/activity
    fireEvent.change(input, { target: { value: "ai conn" } }); expect(screen.getAllByRole("option").length).toBe(1);
    fireEvent.keyDown(input, { key: "Enter" }); expect(nav).toHaveBeenCalledWith({ page: "ai" });
    cleanup(); nav.mockClear(); render(<Harness nav={nav} />); await screen.findAllByText("a.local");
    const opener2 = screen.getByRole("button", { name: "Search" }); opener2.focus(); fireEvent.click(opener2); const input2 = await screen.findByRole("combobox");
    fireEvent.keyDown(input2, { key: "ArrowDown" }); fireEvent.keyDown(input2, { key: "ArrowDown" }); fireEvent.keyDown(input2, { key: "ArrowUp" });
    fireEvent.keyDown(input2, { key: "Escape" }); await waitFor(() => expect(screen.queryByRole("combobox")).toBeNull()); expect(document.activeElement).toBe(opener2);
  });
  it("Escape inside the inspector's token field closes the inspector (discarding the typed token); g/j keys stay ignored while typing", async () => {
    const nav = vi.fn();
    render(wrap(<ShellB route={{ page: "ai" }} navigate={nav} preset="developer" setPreset={() => {}} locale="en" setLocale={() => {}} connection="connected" retryConnection={() => {}} proto="B" setProto={() => {}} showProtoSwitch={false}><AiConnectionsB navigate={nav} preset="developer" locale="en" /></ShellB>, { navigate: nav }));
    fireEvent.click((await screen.findAllByText("tool.p1@1.0.0"))[0]); const insp = await screen.findByRole("complementary", { name: "Details" });
    const tok = within(insp).getByLabelText("Admin token") as HTMLInputElement; tok.focus(); fireEvent.change(tok, { target: { value: "secret" } });
    act(() => { fireEvent.keyDown(tok, { key: "g" }); fireEvent.keyDown(tok, { key: "o" }); }); expect(nav).not.toHaveBeenCalled(); expect(tok.value).toBe("secret");
    act(() => { fireEvent.keyDown(tok, { key: "Escape" }); }); await waitFor(() => expect(screen.queryByRole("complementary", { name: "Details" })).toBeNull());
    fireEvent.click(screen.getAllByText("tool.p1@1.0.0")[0]); const again = await screen.findByRole("complementary", { name: "Details" }); expect((within(again).getByLabelText("Admin token") as HTMLInputElement).value).toBe("");
  });
  it("has a skip link, a main landmark and a labelled connection indicator", async () => {
    render(<Harness nav={() => {}} />); await screen.findAllByText("a.local");
    expect(screen.getByText("Skip to content")).toBeTruthy(); expect(document.getElementById("main")?.tagName).toBe("MAIN");
    expect(screen.getByRole("button", { name: "Connected to MIRA Core" })).toBeTruthy();
  });
});

describe("Investigation inspector on narrow viewports", () => {
  it("starts closed below 1280 px (it is an overlay there) and opens via the Details toggle", async () => {
    Object.defineProperty(window, "innerWidth", { value: 1024, configurable: true });
    render(wrap(<InvestigationB {...common()} eventId="e1" />)); const btn = await screen.findByRole("button", { name: "Details" });
    expect(btn.getAttribute("aria-pressed")).toBe("false"); expect(screen.queryByRole("complementary", { name: "Event inspector" })).toBeNull();
    fireEvent.click(btn); expect(await screen.findByRole("complementary", { name: "Event inspector" })).toBeTruthy();
  });
});

describe("EN / VI", () => {
  it("renders Vietnamese with real diacritics for Overview and Inbox", async () => {
    render(wrap(<OverviewB {...common({ locale: "vi" })} />, { locale: "vi" })); expect(await screen.findByText("Ma trận phạm vi bảo vệ")).toBeTruthy();
    const browser = screen.getByText("Browser Guard", { selector: "th" }).closest("tr")!; expect(within(browser).getByText("Hub chưa nhận được thông tin này")).toBeTruthy(); cleanup();
    render(wrap(<InboxB {...common({ locale: "vi" })} />, { locale: "vi" })); expect(await screen.findByText("Hộp thư bảo mật")).toBeTruthy(); expect(screen.getAllByText("Đã chặn").length).toBeGreaterThan(0);
  });
  it("every b.* key used in the B sources exists in both languages", () => {
    const files: Record<string, string> = (import.meta as any).glob("./*.tsx", { query: "?raw", import: "default", eager: true });
    const keys = new Set<string>(); for (const [name, src] of Object.entries(files)) { if (name.includes(".test.")) continue; for (const m of String(src).matchAll(/["`](b\.[A-Za-z0-9_.]+)["`]/g)) keys.add(m[1]); }
    ["gateway", "advisory", "unsupported"].forEach((k) => { keys.add(`b.ai.med.${k}`); });
    expect(keys.size).toBeGreaterThan(150);
    expect([...keys].filter((k) => !hasKey("en", k) || !hasKey("vi", k))).toEqual([]);
    expect(allKeys("vi").filter((k) => k.startsWith("b.") && !hasKey("en", k))).toEqual([]);
  });
});
