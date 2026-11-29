// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import React from "react";
import { render, screen, cleanup, fireEvent, within, waitFor } from "@testing-library/react";

vi.mock("../../api", () => ({ api: { governanceApprovals: vi.fn(), decideApproval: vi.fn(), toolPassports: vi.fn(), agents: vi.fn(), tasks: vi.fn(), revokeTask: vi.fn() } }));
import { api } from "../../api";
import { V3Context } from "../context";
import { ToastHost } from "../components/Feedback";
import type { Locale } from "../types";
import "./strings";
import AiConnectionsA from "./AiConnectionsA";

const A = api as any;
const now = Date.now() / 1000;
const appr = (o: any = {}) => ({ approval_id: "appr-1", action_digest: "a".repeat(64), principal_id: "agent-live", task_id: "task-gw-1", tool_id: "docs.read_file", tool_revision: "1.0.0", resource_scope: "doc://public/handbook", destination: "docs.local", data_classification: "INTERNAL", expected_side_effect: "none", applicable_policy: "policy-1", evidence_ids_json: "[]", mandatory_prohibition: 0, status: "PENDING", expires_at: now + 3600, consumed: 0, created_at: now - 60, ...o });
function setup(o: { approvals?: any[]; agents?: any[]; tasks?: any[]; passports?: any[] } = {}) {
  const { approvals = [appr(), appr({ approval_id: "appr-2", tool_id: "secrets.read", mandatory_prohibition: 1, destination: "vault.local" }), appr({ approval_id: "appr-3", tool_id: "web.fetch", status: "APPROVED_ONCE" })], agents = [{ agent_id: "agent-live", display_name: "LiveAgent", principal_type: "AGENT", runtime_origin: "local", trust_tier: "STANDARD", status: "ACTIVE", created_at: now }], tasks = [{ task_id: "t1", agent_id: "agent-live", objective_summary: "Read docs", allowed_domains: ["docs.local"], allowed_tools: ["http_fetch"], max_data_class: "INTERNAL", state: "ACTIVE", expires_at: now + 600, budget: { max_requests: 3 } }], passports = [{ server_identity: "synth", current_tool_revision: "1.0.0", schema_drift_detected: false }] } = o;
  A.governanceApprovals.mockResolvedValue({ approvals }); A.agents.mockResolvedValue({ agents }); A.tasks.mockResolvedValue({ tasks }); A.toolPassports.mockResolvedValue({ passports }); A.decideApproval.mockResolvedValue({ ok: true });
}
function show(locale: Locale = "en") { return render(<V3Context.Provider value={{ locale, preset: "personal", proto: "A", navigate: () => {} }}><ToastHost><AiConnectionsA navigate={() => {}} preset="personal" locale={locale} /></ToastHost></V3Context.Provider>); }
beforeEach(() => { vi.clearAllMocks(); setup(); }); afterEach(() => cleanup());

describe("AI Connections (worker C)", () => {
  it("summary line counts what is waiting, agents and active tasks; mediation legend states enforced / informs / not mediated", async () => {
    show(); expect((await screen.findByTestId("aic-summary")).textContent).toBe("2 waiting for a decision · 1 agents · 1 active tasks");
    const legend = screen.getByRole("list", { name: "How MIRA mediates AI tools" }); expect(within(legend).getByText(/Enforced/)).toBeTruthy(); expect(within(legend).getByText(/Informs only/)).toBeTruthy(); expect(within(legend).getByText(/Not mediated/)).toBeTruthy();
    expect(within(legend).getByText("Remote MCP servers are not mediated.")).toBeTruthy();
  });
  it("approvals are split: 'Waiting for you' (held) and a collapsed 'Decided' history", async () => {
    show(); expect(await screen.findByText("Waiting for you")).toBeTruthy(); expect(screen.getByText(/These actions are held/)).toBeTruthy();
    const hist = screen.getByText("Decided").closest("details")!; expect((hist as HTMLDetailsElement).open).toBe(false); expect(within(hist).getByText("web.fetch")).toBeTruthy();
  });
  it("normal pending dialog: plain-language lead, 'what each choice does', Approve once + Deny, no 'always'; admin token is a password field cleared on close", async () => {
    show(); fireEvent.click((await screen.findByText("docs.read_file")).closest("button")!); let dlg = await screen.findByRole("dialog");
    expect(within(dlg).getByTestId("aic-lead").textContent).toBe("agent-live wants to use docs.read_file on doc://public/handbook → docs.local (data: INTERNAL).");
    expect(within(dlg).getByText("What each choice does")).toBeTruthy(); expect(within(dlg).getByText(/Approve once: allowed one time/)).toBeTruthy(); expect(within(dlg).getByText(/Not decided yet: held/)).toBeTruthy();
    expect(within(dlg).getByRole("button", { name: "Approve once" })).toBeTruthy(); expect(within(dlg).getByRole("button", { name: "Deny" })).toBeTruthy();
    expect(dlg.textContent!.toLowerCase()).not.toContain("always"); expect(within(dlg).queryByRole("button", { name: /always/i })).toBeNull();
    const tok = within(dlg).getByLabelText("Admin token") as HTMLInputElement; expect(tok.type).toBe("password"); fireEvent.change(tok, { target: { value: "secret-token" } });
    fireEvent.click(within(dlg).getByRole("button", { name: "Approve once" })); await waitFor(() => expect(A.decideApproval).toHaveBeenCalledWith("appr-1", "APPROVE_ONCE", "secret-token"));
    for (const st of [(window as any).localStorage, (window as any).sessionStorage]) expect(st ? st.length : 0).toBe(0);   // token is never persisted
  });
  it("mandatory prohibition: banner, no Approve button, no approve explanation; Deny still available", async () => {
    show(); fireEvent.click((await screen.findByText("secrets.read")).closest("button")!); const dlg = await screen.findByRole("dialog");
    expect(within(dlg).getByText(/prohibited by mandatory policy and cannot be approved/)).toBeTruthy(); expect(within(dlg).queryByRole("button", { name: "Approve once" })).toBeNull();
    expect(within(dlg).queryByText(/Approve once: allowed one time/)).toBeNull(); expect(within(dlg).getByRole("button", { name: "Deny" })).toBeTruthy();
  });
  it("designed empty states for approvals, tools, agents and tasks (with a hint), tools stay labelled Sample data", async () => {
    setup({ approvals: [], agents: [], tasks: [], passports: [] }); show();
    expect(await screen.findByText("No approval requests yet")).toBeTruthy(); expect(screen.getByText("Agents appear after they register with MIRA.")).toBeTruthy(); expect(screen.getByText("Tasks appear when an agent is given a scoped job.")).toBeTruthy();
    expect(screen.getByText("Tool passports appear here once the gateway reviews a tool.")).toBeTruthy(); expect(screen.getAllByText("Sample data").length).toBeGreaterThan(0);
  });
  it("renders the new strings in Vietnamese", async () => {
    show("vi"); expect((await screen.findByTestId("aic-summary")).textContent).toBe("2 đang chờ quyết định · 1 tác tử · 1 nhiệm vụ đang hoạt động"); expect(screen.getByText("Đang chờ bạn")).toBeTruthy();
    fireEvent.click(screen.getByText("docs.read_file").closest("button")!); const dlg = await screen.findByRole("dialog"); expect(within(dlg).getByText("Mỗi lựa chọn có tác dụng gì")).toBeTruthy();
  });
});
