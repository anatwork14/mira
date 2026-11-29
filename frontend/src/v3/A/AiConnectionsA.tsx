import React, { useState } from "react";
import type { PageProps } from "../types";
import { useAgents, useApprovals, useTasks, useToolPassports, type NormApproval } from "../data";
import { useT, useV3 } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { Dialog } from "../components/Dialog";
import { Icon } from "../components/NavIcon";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { approvalState, taskState } from "../state";
import { Dl, Field, PageHeader, Section, Tag, plainApiError, useTime } from "./parts";
import "./strings.C";

type DecideFn = (id: string, d: "APPROVE_ONCE" | "DENY" | "REVOKE", token: string) => Promise<{ ok: true } | { ok: false; status: number | null; detail: string }>;

/** AI Connections (spec A.7): legend, Approvals (focus dialog, approve-once only), Tools (10 dimensions), Agents, Tasks (limits, revoke). */
export default function AiConnectionsA(_props: PageProps) {
  const t = useT(); const ap = useApprovals(); const ag = useAgents(); const tk = useTasks();
  const pending = (ap.data || []).filter((x) => x.status === "PENDING").length; const activeTasks = (tk.data || []).filter((k) => k.state === "ACTIVE" || k.state === "CREATED").length;
  return (
    <>
      <PageHeader title={t("nav.ai")} description={t("a.ai.desc")} />
      {ap.data && ag.data && tk.data && <p className="t-body a-strong" data-testid="aic-summary">{t("a.aic.summary", { p: pending, a: ag.data.length, t: activeTasks })}</p>}
      <ul className="a-legend" aria-label={t("a.ai.legend")}>
        <li><Icon name="Router" size={18} /><div><div className="t-subsection">{t("a.ai.mediated")} <span className="t-caption v3-muted">· {t("a.aic.enforced")}</span></div><p className="t-body-small v3-secondary">{t("a.ai.mediatedHint")}</p></div></li>
        <li><Icon name="Sparkles" size={18} /><div><div className="t-subsection">{t("a.ai.advisory")} <span className="t-caption v3-muted">· {t("a.aic.informs")}</span></div><p className="t-body-small v3-secondary">{t("a.ai.advisoryHint")}</p></div></li>
        <li><Icon name="Ban" size={18} /><div><div className="t-subsection">{t("a.ai.unsupported")} <span className="t-caption v3-muted">· {t("a.aic.notMediated")}</span></div><p className="t-body-small v3-secondary">{t("a.ai.unsupportedHint")}</p></div></li>
      </ul>
      <ApprovalsSection /><ToolsSection /><AgentsSection /><TasksSection />
    </>
  );
}

function ApprovalsSection() {
  const t = useT(); const { rel } = useTime(); const a = useApprovals(); const toast = useToast(); const [open, setOpen] = useState<NormApproval | null>(null);
  const list = a.data || []; const waiting = list.filter((x) => x.status === "PENDING"); const decided = list.filter((x) => x.status !== "PENDING");
  const row = (x: NormApproval) => (
    <li key={x.id}><button type="button" className="a-row a-row--appr a-rowbtn" onClick={() => setOpen(x)}>
      <StatusBadge info={approvalState(x.status, x.consumed)} />
      <span className="t-body a-strong"><span className="v3-mono">{x.raw.tool_id}</span><span className="v3-muted"> @ {x.raw.tool_revision}</span></span>
      <span className="t-body-small v3-secondary">{x.raw.principal_id} → {x.raw.task_id}</span>
      <span className="t-body-small v3-secondary">{x.raw.destination} · {x.raw.data_classification}</span>
      <span className="t-caption v3-muted">{x.mandatoryProhibition ? t("a.ai.prohibited") : t(x.expiresAt < Date.now() ? "a.ai.expired" : "a.ai.expires", { when: rel(x.expiresAt) })}</span></button></li>);
  return (
    <Section id="a-appr" title={t("a.ai.approvals")} aside={<span className="t-caption v3-muted"><Icon name="Router" size={14} /> {t("a.ai.mediated")}</span>}>
      {a.loading && !a.data ? <Loading rows={3} /> : a.error && !a.data ? <ErrorState message={a.error} onRetry={a.reload} /> : list.length === 0 ? <EmptyState title={t("a.ai.noApprovals")} detail={t("a.ai.noApprovalsHint")} /> : (
        <>
          <h3 className="t-subsection">{t("a.aic.waiting")} <span className="t-caption v3-muted v3-num">({waiting.length})</span></h3>
          {waiting.length === 0 ? <p className="t-body-small v3-secondary">{t("a.aic.nothingWaiting")}</p> : <><p className="t-body-small v3-secondary">{t("a.aic.waitingHint")}</p><ul className="a-rows">{waiting.map(row)}</ul></>}
          {decided.length > 0 && (
            <details className="a-details" open={waiting.length === 0}>
              <summary className="t-subsection">{t("a.aic.decided")} <span className="t-caption v3-muted v3-num">({decided.length})</span></summary>
              <ul className="a-rows">{decided.map(row)}</ul>
            </details>)}
        </>)}
      {open && <ApprovalDialog a={open} onClose={() => setOpen(null)} decide={a.decide} onDone={() => { setOpen(null); toast.push(t("a.ai.recorded")); }} />}
    </Section>
  );
}

/** The admin token lives ONLY in this component's state: it unmounts (token cleared) whenever the dialog closes. There is no "always allow" option anywhere. */
function ApprovalDialog({ a, onClose, decide, onDone }: { a: NormApproval; onClose: () => void; decide: DecideFn; onDone: () => void }) {
  const t = useT(); const { abs } = useTime(); const [token, setToken] = useState(""); const [busy, setBusy] = useState(false); const [err, setErr] = useState<{ detail: string; status: number | null } | null>(null);
  const r = a.raw; const canApprove = a.status === "PENDING" && !a.mandatoryProhibition; const canDeny = a.status === "PENDING"; const canRevoke = a.status === "APPROVED_ONCE" && !a.consumed;
  const go = async (d: "APPROVE_ONCE" | "DENY" | "REVOKE") => { setBusy(true); setErr(null); const res = await decide(a.id, d, token); setBusy(false); if (res.ok) onDone(); else setErr({ detail: res.detail, status: res.status }); };
  const footer = (
    <>
      {canApprove && <button type="button" className="v3-btn" data-variant="primary" disabled={busy} onClick={() => go("APPROVE_ONCE")}>{t("a.ai.approveOnce")}</button>}
      {canDeny && <button type="button" className="v3-btn" data-variant="danger" disabled={busy} onClick={() => go("DENY")}>{t("a.ai.deny")}</button>}
      {canRevoke && <button type="button" className="v3-btn" data-variant="danger" disabled={busy} onClick={() => go("REVOKE")}>{t("a.ai.revoke")}</button>}
    </>);
  return (
    <Dialog open onClose={onClose} title={<span className="v3-mono">{r.tool_id}</span>} footer={footer}>
      <p className="a-inlinegap"><StatusBadge info={approvalState(a.status, a.consumed)} /></p>
      <p className="t-body" data-testid="aic-lead">{t("a.aic.lead", { principal: r.principal_id, tool: r.tool_id, scope: r.resource_scope, dest: r.destination, cls: r.data_classification })}</p>
      {a.mandatoryProhibition && <div className="a-banner" role="alert"><StatusBadge info={{ state: "deny", labelKey: "", icon: "OctagonX" }} label={t("a.ai.mandatory")} /></div>}
      <Dl items={[
        [t("a.ai.digest"), <span key="d" className="v3-mono a-digest" title={r.action_digest}>{String(r.action_digest).slice(0, 20)}…</span>], [t("a.ai.tool"), `${r.tool_id} @ ${r.tool_revision}`], [t("a.ai.principal"), `${r.principal_id} → ${r.task_id}`],
        [t("a.ai.scope"), <span key="s" className="v3-mono">{r.resource_scope}</span>], [t("a.ai.destination"), r.destination], [t("a.ai.dataClass"), r.data_classification], [t("a.ai.sideEffect"), r.expected_side_effect],
        [t("a.ai.policy"), r.applicable_policy], [t("a.ai.evidence"), a.evidenceIds.length ? <span key="e" className="v3-mono">{a.evidenceIds.join(", ")}</span> : t("common.none")], [t("a.ai.expiresAt"), abs(a.expiresAt)]]} />
      <p className="t-body-small v3-secondary">{t("a.ai.digestNote")}</p>
      {a.status === "PENDING" && (
        <div className="a-explain" aria-label={t("a.aic.explain")}>
          <h3 className="t-subsection">{t("a.aic.explain")}</h3>
          <ul className="a-reasons">
            {!a.mandatoryProhibition && <li className="t-body-small">{t("a.aic.exApprove")}</li>}
            <li className="t-body-small">{t("a.aic.exDeny")}</li>
            <li className="t-body-small">{t("a.aic.exHeld")}</li>
          </ul>
        </div>)}
      {(canApprove || canDeny || canRevoke) && (
        <Field label={t("a.ai.token")} hint={t("a.ai.tokenHint")} type="password" value={token} onChange={setToken} />)}
      {err && <div className="a-error" role="alert"><p className="t-body-small">{plainApiError(t, err.status, err.detail)}</p><p className="t-caption v3-mono">{err.detail}</p></div>}
    </Dialog>
  );
}

function ToolsSection() {
  const t = useT(); const q = useToolPassports(); const [openIdx, setOpenIdx] = useState<number | null>(null);
  const list = q.data?.passports || [];
  const listOr = (v: unknown) => (Array.isArray(v) && v.length ? <span className="v3-mono">{(v as string[]).join(", ")}</span> : t("common.none"));
  return (
    <Section id="a-tools" title={t("a.ai.tools")} aside={<Tag state="unknown" label={t("common.sampleData")} />}>
      <p className="t-body-small v3-secondary">{t("a.ai.sampleNote")}</p>
      {q.loading && !q.data ? <Loading rows={2} /> : q.error && !q.data ? <ErrorState message={q.error} onRetry={q.reload} /> : list.length === 0 ? <EmptyState title={t("a.ai.noTools")} detail={t("a.aic.noToolsHint")} /> : (
        <ul className="a-rows">
          {list.map((p, i) => (
            <li key={`${p.server_identity}-${i}`}>
              <button type="button" className="a-row a-row--tool a-rowbtn" aria-expanded={openIdx === i} onClick={() => setOpenIdx(openIdx === i ? null : i)}>
                <span className="t-body a-strong">{p.server_identity}</span><span className="v3-mono v3-muted">{p.current_tool_revision}</span>
                {p.schema_drift_detected ? <Tag state="hold" label={t("a.ai.drift")} /> : <Tag state="info" label={t("a.ai.noDrift")} />}
                <Icon name={openIdx === i ? "ChevronUp" : "ChevronDown"} /></button>
              {openIdx === i && <div className="a-expand"><Dl items={[
                [t("a.ai.d.publisher"), p.publisher_provenance], [t("a.ai.d.server"), p.server_identity], [t("a.ai.d.package"), p.package_integrity], [t("a.ai.d.schema"), p.tool_schema_integrity], [t("a.ai.d.capabilities"), listOr(p.reviewed_capabilities)],
                [t("a.ai.d.sideEffects"), listOr(p.known_side_effects)], [t("a.ai.d.vulns"), listOr(p.vulnerability_evidence)], [t("a.ai.d.coverage"), p.evidence_coverage], [t("a.ai.d.task"), p.task_authorization], [t("a.ai.d.revision"), p.current_tool_revision]]} /></div>}
            </li>))}
        </ul>)}
    </Section>
  );
}

function AgentsSection() {
  const t = useT(); const { rel } = useTime(); const q = useAgents(); const list = q.data || [];
  return (
    <Section id="a-agents" title={t("a.ai.agents")}>
      {q.loading && !q.data ? <Loading rows={2} /> : q.error && !q.data ? <ErrorState message={q.error} onRetry={q.reload} /> : list.length === 0 ? <EmptyState title={t("a.ai.noAgents")} detail={t("a.aic.noAgentsHint")} /> : (
        <ul className="a-rows">{list.map((g) => (
          <li key={g.agent_id} className="a-row a-row--agent"><span className="t-body a-strong">{g.display_name || g.agent_id}</span><span className="t-body-small v3-secondary">{g.principal_type} · {g.runtime_origin}</span>
            <span className="t-body-small v3-secondary">{t("a.ai.tier")}: {g.trust_tier}</span><StatusBadge info={taskState(g.status)} /><span className="t-caption v3-muted">{rel(g.created_at)}</span></li>))}</ul>)}
    </Section>
  );
}

function TasksSection() {
  const t = useT(); const { locale } = useV3(); const { rel, abs } = useTime(); const q = useTasks(); const toast = useToast();
  const [openId, setOpenId] = useState<string | null>(null); const [revoking, setRevoking] = useState<any | null>(null); const list = q.data || [];
  const LIMITS: Array<[string, string]> = [["max_requests", "a.ai.l.requests"], ["max_bytes_out", "a.ai.l.bytesOut"], ["max_bytes_in", "a.ai.l.bytesIn"], ["max_external_calls", "a.ai.l.external"], ["max_writes", "a.ai.l.writes"], ["max_tool_calls", "a.ai.l.toolCalls"], ["max_duration_seconds", "a.ai.l.duration"]];
  const join = (v: unknown) => (Array.isArray(v) && v.length ? <span className="v3-mono">{(v as string[]).join(", ")}</span> : t("common.none"));
  return (
    <Section id="a-tasks" title={t("a.ai.tasks")}>
      {q.loading && !q.data ? <Loading rows={3} /> : q.error && !q.data ? <ErrorState message={q.error} onRetry={q.reload} /> : list.length === 0 ? <EmptyState title={t("a.ai.noTasks")} detail={t("a.aic.noTasksHint")} /> : (
        <ul className="a-rows">
          {list.map((k) => (
            <li key={k.task_id}>
              <button type="button" className="a-row a-row--task a-rowbtn" aria-expanded={openId === k.task_id} onClick={() => setOpenId(openId === k.task_id ? null : k.task_id)}>
                <StatusBadge info={taskState(k.state)} /><span className="t-body a-strong">{k.objective_summary}</span><span className="t-body-small v3-secondary v3-mono">{k.agent_id}</span>
                <span className="t-body-small v3-secondary">{t("a.ai.scopeSummary", { d: (k.allowed_domains || []).length, t: (k.allowed_tools || []).length, c: k.max_data_class })}</span>
                <span className="t-caption v3-muted">{t(Number(k.expires_at) * 1000 < Date.now() ? "a.ai.expired" : "a.ai.expires", { when: rel(k.expires_at) })}</span></button>
              {openId === k.task_id && (
                <div className="a-expand">
                  <Dl items={[[t("a.ai.t.domains"), join(k.allowed_domains)], [t("a.ai.t.tools"), join(k.allowed_tools)], [t("a.ai.t.actions"), join(k.allowed_actions)], [t("a.ai.t.methods"), join(k.allowed_methods)], [t("a.ai.t.maxData"), k.max_data_class], [t("a.ai.t.expires"), abs(k.expires_at)],
                    [t("a.ai.t.delegation"), `${k.delegation_depth ?? 0}${k.parent_task_id ? ` · ${k.parent_task_id}` : ""}`], [t("a.ai.t.signature"), k.signature_alg || "—"]]} />
                  <h3 className="t-subsection">{t("a.ai.limits")}</h3>
                  <Dl items={LIMITS.map(([key, label]) => [t(label), String(k.budget?.[key] ?? "—")] as [string, React.ReactNode])} />
                  {(k.state === "ACTIVE" || k.state === "CREATED") && <button type="button" className="v3-btn" data-variant="danger" onClick={() => setRevoking(k)}>{t("a.ai.revokeTask")}</button>}
                </div>)}
            </li>))}
        </ul>)}
      {revoking && <RevokeDialog task={revoking} onClose={() => setRevoking(null)} revoke={q.revoke} onDone={() => { setRevoking(null); toast.push(t("a.ai.recorded")); }} />}
      <span className="v3-visually-hidden">{locale}</span>
    </Section>
  );
}

function RevokeDialog({ task, onClose, revoke, onDone }: { task: any; onClose: () => void; revoke: (id: string, reason: string, token: string) => Promise<{ ok: true } | { ok: false; status: number | null; detail: string }>; onDone: () => void }) {
  const t = useT(); const [token, setToken] = useState(""); const [reason, setReason] = useState("admin_revoked"); const [busy, setBusy] = useState(false); const [err, setErr] = useState<{ detail: string; status: number | null } | null>(null);
  const go = async () => { setBusy(true); setErr(null); const r = await revoke(task.task_id, reason, token); setBusy(false); if (r.ok) onDone(); else setErr({ detail: r.detail, status: r.status }); };
  return (
    <Dialog open onClose={onClose} title={t("a.ai.revokeTask")} footer={<button type="button" className="v3-btn" data-variant="danger" disabled={busy} onClick={go}>{t("a.ai.revokeTask")}</button>}>
      <p className="t-body">{task.objective_summary}</p><p className="t-body-small v3-secondary v3-mono">{task.task_id}</p>
      <Field label={t("a.ai.reason")} value={reason} onChange={setReason} />
      <Field label={t("a.ai.token")} hint={t("a.ai.tokenHint")} type="password" value={token} onChange={setToken} />
      {err && <div className="a-error" role="alert"><p className="t-body-small">{plainApiError(t, err.status, err.detail)}</p><p className="t-caption v3-mono">{err.detail}</p></div>}
    </Dialog>
  );
}
