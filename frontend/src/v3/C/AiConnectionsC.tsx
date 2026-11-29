import React, { useEffect, useState } from "react";
import "./strings";
import type { Locale, PageProps } from "../types";
import { hasKey, t3 } from "../i18n";
import { useAgents, useApprovals, useTasks, useToolPassports, type NormApproval } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { Dialog } from "../components/Dialog";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { Icon } from "../components/NavIcon";
import { approvalState, taskState } from "../state";
import { relativeTime, toMs } from "../time";
import { PageHeader, Panel } from "./PageHeader";
import { lowerFirst, shortDigest, tpl } from "./util";

type Intent = "approve" | "deny" | "revoke" | "details";
type Decision = "APPROVE_ONCE" | "DENY" | "REVOKE";
const DEC: Record<Exclude<Intent, "details">, Decision> = { approve: "APPROVE_ONCE", deny: "DENY", revoke: "REVOKE" };

/** What a person may still do with an approval. There is deliberately no "always allow", and a mandatory prohibition can never be approved. */
export function availableActions(a: NormApproval): Array<Exclude<Intent, "details">> {
  if (a.status === "PENDING") return a.mandatoryProhibition ? ["deny"] : ["approve", "deny"];
  if (a.status === "APPROVED_ONCE" && !a.consumed) return ["revoke"];
  return [];
}
function errorText(locale: Locale, status: number | null, detail: string): string {
  const key = `c.ai.err.${detail}`; if (hasKey(locale, key)) return t3(locale, key);
  return status === 401 ? t3(locale, "c.ai.err.401") : t3(locale, "c.ai.err.other");
}

function ApprovalDialog({ approval, intent, onClose, decide, locale }: { approval: NormApproval | null; intent: Intent; onClose: () => void; decide: (id: string, d: Decision, token: string) => Promise<any>; locale: Locale }) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const toast = useToast(); const [token, setToken] = useState(""); const [busy, setBusy] = useState(false); const [err, setErr] = useState<{ text: string; raw: string } | null>(null);
  useEffect(() => { setToken(""); setErr(null); setBusy(false); }, [approval?.id]);          // token is memory-only and never survives a different approval / closing
  if (!approval) return null;
  const r = approval.raw; const avail = availableActions(approval); const shown = intent === "details" ? avail : avail.filter((a) => a === intent);
  const run = async (a: Exclude<Intent, "details">) => {
    setBusy(true); setErr(null); const res = await decide(approval.id, DEC[a], token); setBusy(false);
    if (res.ok) { toast.push(T("c.ai.decided"), "ok"); setToken(""); onClose(); } else setErr({ text: errorText(locale, res.status, res.detail), raw: res.detail });
  };
  const rows: Array<[string, React.ReactNode]> = [
    ["c.ai.f.principal", <span key="p"><span className="v3-mono">{r.principal_id}</span> → <span className="v3-mono">{r.task_id}</span></span>],
    ["c.ai.f.tool", <span key="t" className="v3-mono">{r.tool_id}@{r.tool_revision}</span>], ["c.ai.f.resource", <span key="r" className="v3-mono">{r.resource_scope}</span>],
    ["c.ai.f.destination", <span key="d" className="v3-mono">{r.destination}</span>], ["c.ai.f.data", r.data_classification], ["c.ai.f.sideEffect", r.expected_side_effect], ["c.ai.f.policy", r.applicable_policy],
    ["c.ai.f.evidence", approval.evidenceIds.length ? approval.evidenceIds.join(", ") : T("common.none")],
    ["c.ai.f.digest", <span key="g"><span className="v3-mono" title={r.action_digest}>{shortDigest(String(r.action_digest || ""))}</span> <button type="button" className="c-linkbtn" onClick={() => navigator.clipboard?.writeText(String(r.action_digest || ""))}>{T("common.copy")}</button></span>],
  ];
  const label = (a: Exclude<Intent, "details">) => T(a === "approve" ? "c.ai.confirm.approve" : a === "deny" ? "c.ai.confirm.deny" : "c.ai.confirm.revoke");
  return (
    <Dialog open onClose={onClose} title={<>{String(r.tool_id)} <StatusBadge info={approvalState(approval.status, approval.consumed)} /></>} width={600}
      footer={<><button type="button" className="v3-btn" onClick={onClose}>{T("common.cancel")}</button>
        {shown.map((a) => <button key={a} type="button" className="v3-btn" data-variant={a === "approve" ? "primary" : a === "deny" ? "danger" : undefined} disabled={busy} onClick={() => run(a)}>{busy ? T("c.ai.working") : label(a)}</button>)}</>}>
      <div className="c-stack">
        {approval.mandatoryProhibition && <div className="c-banner" role="alert"><Icon name="Ban" size={18} /><span className="t-body-small">{T("c.ai.prohibited")}</span></div>}
        <dl className="c-kv">{rows.map(([k, v]) => <React.Fragment key={k}><dt>{T(k)}</dt><dd>{v}</dd></React.Fragment>)}</dl>
        <p className="t-caption v3-muted">{T("c.ai.digestNote")} {T("c.ai.once")}</p>
        {avail.length > 0 && <label className="c-field-col"><span className="t-label">{T("c.ai.token")}</span>
          <input className="v3-input" type="password" autoComplete="off" spellCheck={false} value={token} onChange={(e) => setToken(e.target.value)} aria-describedby="c-token-hint" />
          <span id="c-token-hint" className="t-caption v3-muted">{T("c.ai.token.hint")}</span></label>}
        {err && <p className="c-dialog-error" role="alert">{err.text} <span className="v3-mono t-caption">({err.raw})</span></p>}
      </div>
    </Dialog>);
}

function ApprovalRow({ a, locale, onOpen }: { a: NormApproval; locale: Locale; onOpen: (a: NormApproval, i: Intent) => void }) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v); const r = a.raw; const acts = availableActions(a);
  return (
    <li className="c-appr">
      <p className="c-appr__ask">{tpl(T("c.ai.ask"), { principal: <strong>{r.principal_id}</strong>, tool: <strong className="v3-mono">{r.tool_id}</strong>, resource: <span className="v3-mono">{r.resource_scope}</span>, destination: <span className="v3-mono">{r.destination}</span>, data: r.data_classification })}</p>
      <div className="c-appr__actions"><StatusBadge info={approvalState(a.status, a.consumed)} /><span className="t-caption v3-muted">{T("c.ai.expires", { time: relativeTime(locale, a.expiresAt) })}</span></div>
      {a.mandatoryProhibition && <div className="c-banner" role="note"><Icon name="Ban" size={18} /><span className="t-body-small">{T("c.ai.prohibited")}</span></div>}
      <div className="c-appr__actions">
        {acts.includes("approve") && <button type="button" className="v3-btn" data-variant="primary" onClick={() => onOpen(a, "approve")}>{T("c.ai.approveOnce")}</button>}
        {acts.includes("deny") && <button type="button" className="v3-btn" onClick={() => onOpen(a, "deny")}>{T("c.ai.deny")}</button>}
        {acts.includes("revoke") && <button type="button" className="v3-btn" onClick={() => onOpen(a, "revoke")}>{T("c.ai.revoke")}</button>}
        <button type="button" className="c-linkbtn t-label" onClick={() => onOpen(a, "details")}>{T("c.ai.details")}</button></div>
    </li>);
}

const CHECKS: Array<[string, string, "text" | "list"]> = [
  ["publisher_provenance", "c.ai.p.publisher", "text"], ["server_identity", "c.ai.p.server", "text"], ["package_integrity", "c.ai.p.package", "text"], ["tool_schema_integrity", "c.ai.p.schema", "text"],
  ["reviewed_capabilities", "c.ai.p.capabilities", "list"], ["known_side_effects", "c.ai.p.sideEffects", "list"], ["vulnerability_evidence", "c.ai.p.vulns", "list"], ["evidence_coverage", "c.ai.p.coverage", "text"],
  ["task_authorization", "c.ai.p.task", "text"], ["current_tool_revision", "c.ai.p.revision", "text"],
];

function RevokeTaskDialog({ task, onClose, revoke, locale }: { task: any | null; onClose: () => void; revoke: (id: string, reason: string, token: string) => Promise<any>; locale: Locale }) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v); const toast = useToast();
  const [token, setToken] = useState(""); const [reason, setReason] = useState(T("c.ai.task.reasonDefault")); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setToken(""); setErr(null); setBusy(false); setReason(T("c.ai.task.reasonDefault")); }, [task?.task_id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!task) return null;
  const go = async () => { setBusy(true); setErr(null); const res = await revoke(task.task_id, reason, token); setBusy(false); if (res.ok) { toast.push(T("c.ai.task.revoked"), "ok"); setToken(""); onClose(); } else setErr(errorText(locale, res.status, res.detail)); };
  return (
    <Dialog open onClose={onClose} title={`${T("c.ai.task.revoke")}: ${task.objective_summary}`} footer={<><button type="button" className="v3-btn" onClick={onClose}>{T("common.cancel")}</button><button type="button" className="v3-btn" data-variant="danger" disabled={busy} onClick={go}>{busy ? T("c.ai.working") : T("c.ai.task.revoke")}</button></>}>
      <div className="c-stack">
        <p className="t-body-small v3-secondary"><span className="v3-mono">{task.task_id}</span></p>
        <label className="c-field-col"><span className="t-label">{T("c.ai.task.reason")}</span><input className="v3-input" value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <label className="c-field-col"><span className="t-label">{T("c.ai.token")}</span><input className="v3-input" type="password" autoComplete="off" spellCheck={false} value={token} onChange={(e) => setToken(e.target.value)} /><span className="t-caption v3-muted">{T("c.ai.token.hint")}</span></label>
        {err && <p className="c-dialog-error" role="alert">{err}</p>}
      </div>
    </Dialog>);
}

export default function AiConnectionsC({ locale }: PageProps) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const appr = useApprovals(); const tools = useToolPassports(); const agents = useAgents(); const tasks = useTasks();
  const [dlg, setDlg] = useState<{ a: NormApproval; intent: Intent } | null>(null);
  const [histOpen, setHistOpen] = useState(false); const [checksOpen, setChecksOpen] = useState<string | null>(null);
  const [limitsOpen, setLimitsOpen] = useState<string | null>(null); const [revokeTask, setRevokeTask] = useState<any | null>(null);
  const all = appr.data ?? []; const pending = all.filter((a) => a.status === "PENDING"); const history = all.filter((a) => a.status !== "PENDING");
  // keep the dialog bound to the live row so a status change after deciding shows correctly
  const liveDlg = dlg ? { ...dlg, a: all.find((x) => x.id === dlg.a.id) ?? dlg.a } : null;

  const taskList = tasks.data ?? []; const agentList = agents.data ?? [];
  const agentIds = [...new Set([...agentList.map((a: any) => a.agent_id), ...taskList.map((t: any) => t.agent_id)])];

  return (
    <>
      <PageHeader title={T("c.ai.title")} lead={T("c.ai.lead")} />
      <Panel id="c-ai-intro">
        <p className="t-body v3-secondary">{T("c.ai.intro")}</p>
        <div className="c-meds">
          {([["gateway", "Router"], ["advisory", "Sparkles"], ["unsupported", "Ban"]] as const).map(([k, icon]) => (
            <div key={k} className="c-med"><span className="c-med__tag" data-kind={k}><Icon name={icon} />{T(`c.ai.med.${k}`)}</span><p className="t-body-small v3-secondary">{T(`c.ai.med.${k}.d`)}</p></div>))}
        </div>
      </Panel>

      <Panel id="c-ai-waiting" title={T("c.ai.waiting")}>
        {appr.loading && !appr.data && <Loading rows={2} />}{appr.error && !appr.data && <ErrorState message={appr.error} onRetry={appr.reload} />}
        {appr.data && (pending.length === 0 ? <EmptyState title={all.length === 0 ? T("c.ai.waiting.empty") : T("c.ai.waiting.none")} /> : <ul className="c-stack" style={{ listStyle: "none", margin: 0, padding: 0 }}>{pending.map((a) => <ApprovalRow key={a.id} a={a} locale={locale} onOpen={(x, i) => setDlg({ a: x, intent: i })} />)}</ul>)}
        {history.length > 0 && (<div className="c-stack">
          <button type="button" className="c-disclose" aria-expanded={histOpen} onClick={() => setHistOpen((v) => !v)}><Icon name={histOpen ? "ChevronUp" : "ChevronDown"} />{histOpen ? T("c.ai.historyHide") : T("c.ai.historyShow", { n: history.length })}</button>
          {histOpen && <ul className="c-stack" style={{ listStyle: "none", margin: 0, padding: 0 }} aria-label={T("c.ai.history")}>{history.map((a) => <ApprovalRow key={a.id} a={a} locale={locale} onOpen={(x, i) => setDlg({ a: x, intent: i })} />)}</ul>}</div>)}
      </Panel>

      <Panel id="c-ai-tools" title={<>{T("c.ai.tools")} <span className="c-sample" style={{ marginLeft: 8 }}>{T("c.ai.tools.sample")}</span></>}>
        <p className="t-caption v3-muted">{T("c.ai.tools.sampleNote")}</p>
        {tools.loading && !tools.data && <Loading rows={2} />}{tools.error && !tools.data && <ErrorState message={tools.error} onRetry={tools.reload} />}
        {tools.data && (tools.data.passports.length === 0 ? <EmptyState title={T("c.ai.tools.empty")} /> : (
          <div className="c-tools">{tools.data.passports.map((p: any, i: number) => { const id = `${p.server_identity}-${i}`; const open = checksOpen === id; return (
            <div key={id} className="c-tool">
              <h3 className="t-subsection v3-mono">{p.server_identity}</h3><p className="t-caption v3-muted">{T("c.ai.tools.rev", { v: p.current_tool_revision })}</p>
              <StatusBadge info={p.schema_drift_detected ? { state: "hold", labelKey: "state.hold", icon: "CirclePause" } : { state: "info", labelKey: "state.info", icon: "Info" }} label={T(p.schema_drift_detected ? "c.ai.tools.drift" : "c.ai.tools.noDrift")} />
              <button type="button" className="c-disclose" aria-expanded={open} onClick={() => setChecksOpen(open ? null : id)}>{open ? T("c.ai.tools.hideChecks") : T("c.ai.tools.checks")}</button>
              {open && <dl className="c-kv">{CHECKS.map(([f, k, kind]) => <React.Fragment key={f}><dt>{T(k)}</dt><dd>{kind === "list" ? ((p[f] || []).length ? (p[f] as string[]).join(", ") : T("common.none")) : String(p[f] ?? "—")}</dd></React.Fragment>)}</dl>}
            </div>); })}</div>))}
        <p className="t-caption v3-muted c-iconline"><Icon name="Ban" size={14} />{T("c.ai.tools.remote")}</p>
      </Panel>

      <Panel id="c-ai-agents" title={T("c.ai.agents")}>
        {(agents.loading || tasks.loading) && !agents.data && <Loading rows={3} />}{(agents.error || tasks.error) && !agents.data && <ErrorState message={agents.error || tasks.error || ""} onRetry={() => { agents.reload(); tasks.reload(); }} />}
        {agents.data && agentIds.length === 0 && <EmptyState title={T("c.ai.agents.empty")} />}
        {agentIds.map((id) => { const ag = agentList.find((a: any) => a.agent_id === id); const mine = taskList.filter((t: any) => t.agent_id === id); return (
          <div key={id} className="c-agent">
            <div className="c-covrow__head"><h3 className="t-subsection">{ag?.display_name || id}</h3>{ag && <StatusBadge info={taskState(ag.status)} />}</div>
            {ag && <p className="t-caption v3-muted">{T("c.ai.agentMeta", { type: ag.principal_type, origin: ag.runtime_origin, tier: ag.trust_tier })} · {T("c.ai.created", { time: relativeTime(locale, ag.created_at) })}</p>}
            {mine.length === 0 && <p className="t-body-small v3-muted">{T("c.ai.task.noTasks")}</p>}
            {mine.map((tk: any) => { const open = limitsOpen === tk.task_id; const st = taskState(tk.state); const b = tk.budget || {}; return (
              <div key={tk.task_id} className="c-taskrow">
                <div className="c-taskrow__main"><StatusBadge info={st} />
                  <p className="t-body-small">{T("c.ai.task.sentence", { objective: tk.objective_summary, n: (tk.allowed_domains || []).length, m: (tk.allowed_tools || []).length, max: tk.max_data_class, state: lowerFirst(T(st.labelKey)), time: relativeTime(locale, toMs(tk.expires_at)) })}</p></div>
                <div className="c-appr__actions">
                  <button type="button" className="c-disclose" aria-expanded={open} onClick={() => setLimitsOpen(open ? null : tk.task_id)}>{open ? T("c.ai.limits.hide") : T("c.ai.limits.show")}</button>
                  {(tk.state === "ACTIVE" || tk.state === "CREATED") && <button type="button" className="v3-btn" data-variant="danger" onClick={() => setRevokeTask(tk)}>{T("c.ai.task.revoke")}</button>}</div>
                {open && (<div className="c-stack">
                  <dl className="c-kv">
                    <dt>{T("c.ai.l.domains")}</dt><dd className="v3-mono">{(tk.allowed_domains || []).join(", ") || T("c.ai.none")}</dd><dt>{T("c.ai.l.tools")}</dt><dd className="v3-mono">{(tk.allowed_tools || []).join(", ") || T("c.ai.none")}</dd>
                    <dt>{T("c.ai.l.actions")}</dt><dd className="v3-mono">{(tk.allowed_actions || []).join(", ") || T("c.ai.none")}</dd><dt>{T("c.ai.l.methods")}</dt><dd className="v3-mono">{(tk.allowed_methods || []).join(", ") || T("c.ai.none")}</dd>
                    <dt>{T("c.ai.l.delegation")}</dt><dd>{tk.delegation_depth ?? 0}</dd><dt>{T("c.ai.l.parent")}</dt><dd className="v3-mono">{tk.parent_task_id || T("c.ai.none")}</dd><dt>{T("c.ai.l.signature")}</dt><dd className="v3-mono">{tk.signature_alg || "—"}</dd></dl>
                  <h4 className="t-subsection">{T("c.ai.limits")}</h4>
                  <dl className="c-kv">{([["requests", "max_requests"], ["out", "max_bytes_out"], ["in", "max_bytes_in"], ["external", "max_external_calls"], ["writes", "max_writes"], ["tools", "max_tool_calls"], ["duration", "max_duration_seconds"]] as const).map(([k, f]) => <React.Fragment key={k}><dt>{T(`c.ai.b.${k}`)}</dt><dd className="v3-num">{b[f] ?? "—"}</dd></React.Fragment>)}</dl></div>)}
              </div>); })}
          </div>); })}
      </Panel>

      {liveDlg && <ApprovalDialog approval={liveDlg.a} intent={liveDlg.intent} onClose={() => setDlg(null)} decide={appr.decide} locale={locale} />}
      <RevokeTaskDialog task={revokeTask} onClose={() => setRevokeTask(null)} revoke={tasks.revoke} locale={locale} />
    </>
  );
}
