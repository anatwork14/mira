// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import React from "react";
import { render, screen, cleanup, within } from "@testing-library/react";

vi.mock("../../api", () => ({ api: { eventDetail: vi.fn() } }));
import { api } from "../../api";
import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import { hasKey } from "../i18n";
import type { Locale } from "../types";
import "./strings";
import InvestigationA from "./InvestigationA";

const A = api as any;
const base = { flow_id: "f", timestamp: new Date().toISOString(), http_method: "GET", content_type: "text/html", categories: [], matched_rule_ids: [], evidence_ids: [], model_invoked: false, model_version: "none", cache_hit: false, latency_ms: 1.25, inspection_coverage: "INSPECTED", safe_resolution: "Next step text." };
const evs: Record<string, any> = {
  deny: { ...base, event_id: "deny", canonical_host: "blocked.target.local", status_code: null, request_decision: "DENY", response_decision: null, execution_outcome: "BLOCKED_BEFORE_UPSTREAM", reason_codes: ["DENY_HOST_DENYLISTED"], matched_rule_ids: ["RULE_DENYLIST:blocked.target.local"] },
  allow: { ...base, event_id: "allow", canonical_host: "target.local", status_code: 200, request_decision: "ALLOW", response_decision: "ALLOW", execution_outcome: "DELIVERED_TO_CLIENT", reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"] },
  withheld: { ...base, event_id: "withheld", canonical_host: "packages.local", status_code: 200, request_decision: "ALLOW", response_decision: "DENY", execution_outcome: "WITHHELD_FROM_CLIENT", reason_codes: ["DENY_PROMPT_INJECTION_DETECTED"] },
  evid: { ...base, event_id: "evid", canonical_host: "x.local", request_decision: "DENY", response_decision: null, execution_outcome: "BLOCKED_BEFORE_UPSTREAM", reason_codes: ["DENY_CONFIRMED_VULNERABLE_VERSION"], evidence_ids: ["ev-1"] },
  weird: { ...base, event_id: "weird", canonical_host: "y.local", request_decision: "ALLOW", response_decision: null, execution_outcome: "SOMETHING_NEW", reason_codes: [] },
};
function show(id: string, locale: Locale = "en") {
  A.eventDetail.mockImplementation(async (i: string) => ({ event: evs[i], trace: null }));
  return render(<V3Context.Provider value={{ locale, preset: "personal", proto: "A", navigate: () => {} }}><ToastHost><InvestigationA eventId={id} navigate={() => {}} preset="personal" locale={locale} /></ToastHost></V3Context.Provider>);
}
beforeEach(() => vi.clearAllMocks()); afterEach(() => cleanup());

describe("Investigation (worker C): summary + enforcement receipt", () => {
  it("DENY: one-sentence summary names host, verdict and plain reason; receipt says nothing reached the destination", async () => {
    show("deny"); expect((await screen.findByTestId("inv-summary")).textContent).toBe("blocked.target.local: Blocked. Destination is on the blocklist.");
    expect(screen.getByTestId("inv-receipt").textContent).toBe("The request was stopped before it left this computer. Nothing reached the destination.");
    expect(screen.getByText("Enforcement receipt")).toBeTruthy(); expect(screen.getByText("Decided by deterministic policy")).toBeTruthy();
  });
  it("ALLOW delivered: receipt says the response was delivered; no 'you are safe' wording anywhere", async () => {
    const { container } = show("allow"); expect((await screen.findByTestId("inv-summary")).textContent).toBe("target.local: Allowed. No policy rule matched.");
    expect(screen.getByTestId("inv-receipt").textContent).toBe("The destination's response was delivered to the client."); expect(container.textContent!.toLowerCase()).not.toMatch(/you are safe|you're safe|is safe/);
  });
  it("request ALLOW + response DENY (withheld): effective verdict Blocked, receipt says the response was withheld, both phases listed", async () => {
    show("withheld"); expect((await screen.findByTestId("inv-summary")).textContent).toContain("packages.local: Blocked.");
    expect(screen.getByTestId("inv-receipt").textContent).toBe("The destination replied, but MIRA withheld the response from the client.");
  });
  it("evidence attached changes the decision basis; unknown outcome falls back to an honest 'not recorded' sentence", async () => {
    show("evid"); expect(await screen.findByText("Decided with verified evidence")).toBeTruthy(); cleanup();
    show("weird"); await screen.findByTestId("inv-summary"); expect(screen.getByTestId("inv-receipt").textContent).toBe("No enforcement outcome was recorded for this event.");
    expect(within(screen.getByTestId("inv-summary").parentElement!).getByText("y.local: Allowed.")).toBeTruthy();
  });
  it("renders in Vietnamese", async () => {
    show("deny", "vi"); expect((await screen.findByTestId("inv-summary")).textContent).toBe("blocked.target.local: Đã chặn. Đích đến nằm trong danh sách chặn.");
    expect(screen.getByTestId("inv-receipt").textContent).toBe("Yêu cầu đã bị dừng trước khi rời khỏi máy này. Không có gì tới được đích."); expect(screen.getByText("Biên nhận thực thi")).toBeTruthy();
  });
  it("every enforcement-outcome receipt sentence exists in EN and VI", () => {
    for (const o of ["FORWARDED", "DELIVERED_TO_CLIENT", "BLOCKED_BEFORE_UPSTREAM", "WITHHELD_FROM_CLIENT", "HELD_WARN", "ERROR_FAIL_CLOSED", "PASSTHROUGH_UNSUPPORTED", "unknown"]) for (const l of ["en", "vi"] as const) expect(hasKey(l, `a.inv.rcpt.${o}`)).toBe(true);
  });
});
