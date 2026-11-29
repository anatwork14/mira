import React, { useEffect, useMemo, useState } from "react";
import { Ban, Router, Sparkles } from "lucide-react";
import type { PageProps } from "../types";
import { useT } from "../context";
import { useAgents, useApprovals, useTasks, useToolPassports, type NormApproval } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { Dialog } from "../components/Dialog";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { approvalState, taskState, type StateInfo } from "../state";
import { absoluteTime, relativeTime, toMs } from "../time";
import { CopyButton, Inspector, KV, ListPortal, Section, Tabs, useBKeys, useListNav } from "./common";
import "./strings";

type TabId = "approvals" | "tools" | "agents" | "tasks";
const EMPTY_APPR: NormApproval[] = [];
const ERR_KEYS: Record<string, string> = { MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN: "b.ai.err.mandatory", APPROVAL_NOT_FOUND: "b.ai.err.notfound", "Unauthorized management operation": "b.ai.err.unauthorized" };

interface Col<T> { key: string; header: string; cell: (r: T) => React.ReactNode; mono?: boolean; className?: string; }
function DenseTable<T extends { id: string }>({ rows, cols, selected, onSelect, label, foot, rowLabel }: { rows: T[]; cols: Col<T>[]; selected?: string; onSelect: (id: string) => void; label: string; foot?: React.ReactNode; rowLabel: (r: T) => string }) {
  return (
    <div className="b-tablewrap b-tablewrap--tall">
      <table className="b-table b-table--sticky" aria-label={label}>
        <thead><tr>{cols.map((c) => <th key={c.key} scope="col">{c.header}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} data-open={selected === r.id} onClick={(e) => { if (!(e.target as HTMLElement).closest("button,a,input")) onSelect(r.id); }}>
              {cols.map((c, i) => <td key={c.key} className={c.className}>{i === 0 ? <button type="button" className="b-rowbtn" aria-label={rowLabel(r)} aria-current={selected === r.id ? "true" : undefined} onClick={() => onSelect(r.id)}>{c.cell(r)}</button> : (c.mono ? <span className="v3-mono">{c.cell(r)}</span> : c.cell(r))}</td>)}
            </tr>))}
          {foot}
        </tbody>
      </table>
    </div>
  );
}
const Mediation = ({ kind, t }: { kind: "gateway" | "advisory" | "unsupported"; t: ReturnType<typeof useT> }) => {
  const label = t(`b.ai.med.${kind}`); const I = kind === "gateway" ? Router : kind === "advisory" ? Sparkles : Ban;
  return <span className="b-med" title={label} role="img" aria-label={label}><I width={14} height={14} aria-hidden="true" /></span>;
};

export default function AiConnectionsB({ locale }: PageProps) {
  const t = useT();
  const [tab, setTab] = useState<TabId>("approvals"); const [sel, setSel] = useState<string | undefined>();
  const appr = useApprovals(); const tools = useToolPassports(); const agents = useAgents(); const tasks = useTasks();
  useEffect(() => setSel(undefined), [tab]);
  useBKeys((k) => { if (k === "Escape") setSel(undefined); });

  const approvals = appr.data ?? EMPTY_APPR; const pending = approvals.filter((a) => a.status === "PENDING").length;
  const passports = (tools.data?.passports || []).map((p: any) => ({ ...p, id: String(p.server_identity) }));
  const agentRows = (agents.data || []).map((a: any) => ({ ...a, id: a.agent_id }));
  const taskRows = (tasks.data || []).map((x: any) => ({ ...x, id: x.task_id }));
  const ids = tab === "approvals" ? approvals.map((a) => a.id) : tab === "tools" ? passports.map((p: any) => p.id) : tab === "agents" ? agentRows.map((a: any) => a.id) : taskRows.map((x: any) => x.id);
  useListNav(ids, sel, setSel, undefined, true);
  const cur = tab === "approvals" ? appr : tab === "tools" ? tools : tab === "agents" ? agents : tasks;
  const selApproval = approvals.find((a) => a.id === sel); const selPassport = passports.find((p: any) => p.id === sel); const selAgent = agentRows.find((a: any) => a.id === sel); const selTask = taskRows.find((x: any) => x.id === sel);
  const rel = (v: unknown) => <time title={absoluteTime(locale, v)}>{relativeTime(locale, v)}</time>;

  const approvalCols: Col<NormApproval>[] = [
    { key: "status", header: t("b.ai.c.status"), cell: (a) => <StatusBadge info={approvalState(a.status, a.consumed)} /> },
    { key: "tool", header: t("b.ai.c.tool"), mono: true, cell: (a) => `${a.raw.tool_id}@${a.raw.tool_revision}` },
    { key: "principal", header: t("b.ai.c.principal"), mono: true, cell: (a) => a.raw.principal_id },
    { key: "task", header: t("b.ai.c.task"), mono: true, cell: (a) => a.raw.task_id },
    { key: "dest", header: t("b.ai.c.destination"), mono: true, cell: (a) => a.raw.destination },
    { key: "class", header: t("b.ai.c.dataClass"), cell: (a) => <span className="t-caption">{a.raw.data_classification}</span> },
    { key: "created", header: t("b.ai.c.created"), cell: (a) => <span className="t-caption v3-muted">{rel(a.createdAt)}</span> },
    { key: "expires", header: t("b.ai.c.expires"), cell: (a) => <span className="t-caption v3-muted">{rel(a.expiresAt)}</span> },
    { key: "med", header: t("b.ai.c.mediation"), cell: () => <Mediation kind="gateway" t={t} /> },
  ];

  useEffect(() => { (document.querySelector('.b-caserow[aria-current="true"]') as HTMLElement | null)?.scrollIntoView?.({ block: "nearest" }); }, [sel, approvals.length]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="b-page b-ai" data-inspector={sel ? "open" : "closed"}>
      {tab === "approvals" && (
        <ListPortal label={t("b.ai.listLabel")}>
          <ul className="b-caselist">{approvals.map((a) => (
            <li key={a.id}><button type="button" className="b-caserow" aria-current={sel === a.id ? "true" : undefined} onClick={() => setSel(a.id)}>
              <span className="b-caserow__l1"><StatusBadge info={approvalState(a.status, a.consumed)} iconOnly /><span className="v3-mono b-ellipsis">{a.raw.tool_id}@{a.raw.tool_revision}</span></span>
              <span className="b-caserow__l2 t-caption v3-muted"><span className="b-ellipsis v3-mono">{a.raw.destination}</span><span>{rel(a.createdAt)}</span></span></button></li>))}</ul>
          {!appr.loading && approvals.length === 0 && <p className="t-caption v3-muted b-pad">{t("b.ai.noApprovalsShort")}</p>}
        </ListPortal>
      )}
      <div className="b-ai__main">
        <header className="b-pagehead"><div><h1 className="t-page-title">{t("nav.ai")}</h1><p className="t-body-small v3-secondary">{t("b.ai.desc")}</p></div></header>
        <p className="b-legend t-caption v3-muted" aria-label={t("b.ai.legend")}>
          <span><Mediation kind="gateway" t={t} /> {t("b.ai.med.gateway")}: {t("b.ai.med.gatewayDesc")}</span>
          <span><Mediation kind="advisory" t={t} /> {t("b.ai.med.advisory")}: {t("b.ai.med.advisoryDesc")}</span>
          <span><Mediation kind="unsupported" t={t} /> {t("b.ai.med.unsupported")}: {t("b.ai.med.unsupportedDesc")}</span>
        </p>
        <Tabs<TabId> label={t("nav.ai")} value={tab} onChange={setTab} tabs={[{ id: "approvals", label: `${t("b.ai.tab.approvals")} (${pending})` }, { id: "tools", label: t("b.ai.tab.tools") }, { id: "agents", label: t("b.ai.tab.agents") }, { id: "tasks", label: t("b.ai.tab.tasks") }]} />
        {cur.error && <ErrorState message={cur.error} onRetry={cur.reload} />}
        {cur.loading && !cur.data && <Loading rows={5} />}
        <div role="tabpanel">
          {tab === "approvals" && !appr.error && (approvals.length === 0 && !appr.loading ? <EmptyState title={t("b.ai.noApprovals")} detail={t("b.ai.noApprovalsDetail")} /> : <DenseTable rows={approvals} cols={approvalCols} selected={sel} onSelect={setSel} label={t("b.ai.tab.approvals")} rowLabel={(a) => `${a.raw.tool_id}@${a.raw.tool_revision} → ${a.raw.destination}`} />)}
          {tab === "tools" && !tools.error && tools.data && (
            <>
              <p className="b-sample t-caption" role="note"><StatusBadge info={{ state: "info", labelKey: "common.sampleData", icon: "Info" }} /> <span className="v3-muted">{t("b.ai.sampleNote")}</span></p>
              <DenseTable rows={passports} selected={sel} onSelect={setSel} label={t("b.ai.tab.tools")} rowLabel={(p: any) => `${p.server_identity}@${p.current_tool_revision}`}
                cols={[
                  { key: "id", header: t("b.ai.c.server"), mono: true, cell: (p: any) => p.server_identity },
                  { key: "rev", header: t("b.ai.c.revision"), mono: true, cell: (p: any) => p.current_tool_revision },
                  { key: "drift", header: t("b.ai.c.drift"), cell: (p: any) => <StatusBadge info={p.schema_drift_detected ? { state: "hold", labelKey: "b.ai.drift.yes", icon: "CirclePause" } : { state: "info", labelKey: "b.ai.drift.no", icon: "Info" }} /> },
                  { key: "cov", header: t("b.ai.c.coverage"), mono: true, cell: (p: any) => p.evidence_coverage },
                  { key: "auth", header: t("b.ai.c.authorization"), mono: true, cell: (p: any) => p.task_authorization },
                  { key: "med", header: t("b.ai.c.mediation"), cell: () => <Mediation kind="gateway" t={t} /> },
                ]}
                foot={<tr className="b-staticrow"><td colSpan={6}><Mediation kind="unsupported" t={t} /> <span className="t-body-small">{t("b.ai.remoteNotMediated")}</span></td></tr>} />
            </>
          )}
          {tab === "agents" && !agents.error && agents.data && (agentRows.length === 0 ? <EmptyState title={t("b.ai.noAgents")} /> : <DenseTable rows={agentRows} selected={sel} onSelect={setSel} label={t("b.ai.tab.agents")} rowLabel={(a: any) => a.display_name || a.agent_id}
            cols={[{ key: "n", header: t("b.ai.c.agent"), cell: (a: any) => a.display_name || a.agent_id }, { key: "type", header: t("b.ai.c.type"), cell: (a: any) => <span className="t-caption">{a.principal_type}</span> }, { key: "origin", header: t("b.ai.c.origin"), cell: (a: any) => <span className="t-caption">{a.runtime_origin}</span> },
              { key: "tier", header: t("b.ai.c.tier"), cell: (a: any) => <span className="t-caption">{a.trust_tier}</span> }, { key: "st", header: t("b.ai.c.status"), cell: (a: any) => <StatusBadge info={taskState(a.status)} /> }, { key: "cr", header: t("b.ai.c.created"), cell: (a: any) => <span className="t-caption v3-muted">{rel(a.created_at)}</span> }]} />)}
          {tab === "tasks" && !tasks.error && tasks.data && (taskRows.length === 0 ? <EmptyState title={t("b.ai.noTasks")} /> : <DenseTable rows={taskRows} selected={sel} onSelect={setSel} label={t("b.ai.tab.tasks")} rowLabel={(x: any) => x.objective_summary || x.task_id}
            cols={[{ key: "st", header: t("b.ai.c.status"), cell: (x: any) => <StatusBadge info={taskState(x.state)} /> }, { key: "obj", header: t("b.ai.c.objective"), cell: (x: any) => <span className="t-body-small">{x.objective_summary}</span> }, { key: "ag", header: t("b.ai.c.agent"), mono: true, cell: (x: any) => x.agent_id },
              { key: "dom", header: t("b.ai.c.domains"), cell: (x: any) => <span className="v3-num">{(x.allowed_domains || []).length}</span> }, { key: "tools", header: t("b.ai.c.tools"), cell: (x: any) => <span className="v3-num">{(x.allowed_tools || []).length}</span> }, { key: "dc", header: t("b.ai.c.maxData"), cell: (x: any) => <span className="t-caption">{x.max_data_class}</span> }, { key: "exp", header: t("b.ai.c.expires"), cell: (x: any) => <span className="t-caption v3-muted">{rel(x.expires_at)}</span> }]} />)}
        </div>
      </div>

      {tab === "approvals" && selApproval && <ApprovalInspector key={selApproval.id} a={selApproval} onClose={() => setSel(undefined)} decide={appr.decide} locale={locale} />}
      {tab === "tools" && selPassport && <Inspector label={t("b.ai.inspector")} onClose={() => setSel(undefined)} title={<span className="v3-mono">{selPassport.server_identity}</span>} subtitle={<StatusBadge info={{ state: "info", labelKey: "common.sampleData", icon: "Info" }} />}>
        <Section title={t("b.ai.tool.dimensions")}><KV rows={[
          { k: t("b.ai.d.publisher"), v: selPassport.publisher_provenance, mono: true }, { k: t("b.ai.d.server"), v: selPassport.server_identity, mono: true }, { k: t("b.ai.d.package"), v: selPassport.package_integrity, mono: true }, { k: t("b.ai.d.schema"), v: selPassport.tool_schema_integrity, mono: true },
          { k: t("b.ai.d.capabilities"), v: (selPassport.reviewed_capabilities || []).join(", ") || t("common.none"), mono: true }, { k: t("b.ai.d.sideEffects"), v: (selPassport.known_side_effects || []).join(", ") || t("common.none"), mono: true },
          { k: t("b.ai.d.vulns"), v: (selPassport.vulnerability_evidence || []).join(", ") || t("common.none"), mono: true }, { k: t("b.ai.d.coverage"), v: selPassport.evidence_coverage, mono: true }, { k: t("b.ai.d.auth"), v: selPassport.task_authorization, mono: true }, { k: t("b.ai.d.revision"), v: selPassport.current_tool_revision, mono: true }]} /></Section></Inspector>}
      {tab === "agents" && selAgent && <Inspector label={t("b.ai.inspector")} onClose={() => setSel(undefined)} title={selAgent.display_name || selAgent.agent_id} subtitle={<StatusBadge info={taskState(selAgent.status)} />}>
        <KV rows={[{ k: t("b.ai.c.agent"), v: selAgent.agent_id, mono: true }, { k: t("b.ai.c.type"), v: selAgent.principal_type }, { k: t("b.ai.c.origin"), v: selAgent.runtime_origin }, { k: t("b.ai.c.tier"), v: selAgent.trust_tier }, { k: t("b.ai.c.created"), v: absoluteTime(locale, selAgent.created_at) }, { k: t("b.ai.keyId"), v: selAgent.key_id || t("common.notReported"), mono: true }]} /></Inspector>}
      {tab === "tasks" && selTask && <TaskInspector key={selTask.id} x={selTask} onClose={() => setSel(undefined)} revoke={tasks.revoke} locale={locale} />}
    </div>
  );
}

function errorText(t: ReturnType<typeof useT>, detail: string, status: number | null) {
  const key = ERR_KEYS[detail] ?? (status === 401 ? "b.ai.err.unauthorized" : undefined);
  return <><span className="v3-mono">{detail}</span>{key && <> — {t(key)}</>}</>;
}

function TokenField({ value, onChange, id }: { value: string; onChange: (v: string) => void; id: string }) {
  const t = useT();
  return <div className="b-tokenfield"><label htmlFor={id} className="t-caption v3-muted">{t("b.ai.token")}</label><input id={id} className="v3-input" type="password" autoComplete="off" spellCheck={false} value={value} onChange={(e) => onChange(e.target.value)} aria-describedby={`${id}-h`} /><span id={`${id}-h`} className="t-caption v3-muted">{t("b.ai.tokenHint")}</span></div>;
}

function ApprovalInspector({ a, onClose, decide, locale }: { a: NormApproval; onClose: () => void; decide: ReturnType<typeof useApprovals>["decide"]; locale: "en" | "vi" }) {
  const t = useT(); const toast = useToast(); const [token, setToken] = useState(""); const [err, setErr] = useState<React.ReactNode>(null); const [busy, setBusy] = useState(false);
  const r = a.raw; const canRevoke = a.status === "APPROVED_ONCE" && !a.consumed;
  const run = async (d: "APPROVE_ONCE" | "DENY" | "REVOKE") => {
    setBusy(true); setErr(null); const res = await decide(a.id, d, token); setBusy(false);
    if (res.ok) { toast.push(t("b.ai.recorded")); setToken(""); } else setErr(errorText(t, res.detail, res.status));
  };
  return (
    <Inspector label={t("b.ai.inspector")} onClose={onClose} title={<span className="v3-mono">{r.tool_id}@{r.tool_revision}</span>} subtitle={<StatusBadge info={approvalState(a.status, a.consumed)} />}
      footer={<div className="b-actions">
        <TokenField id={`b-token-${a.id}`} value={token} onChange={setToken} />
        {err && <p className="b-err t-caption" role="alert">{err}</p>}
        <div className="b-actions__row">
          {a.status === "PENDING" && !a.mandatoryProhibition && <button type="button" className="v3-btn b-btn-sm" data-variant="primary" disabled={busy} onClick={() => void run("APPROVE_ONCE")}>{t("b.ai.approveOnce")}</button>}
          {a.status === "PENDING" && <button type="button" className="v3-btn b-btn-sm" data-variant="danger" disabled={busy} onClick={() => void run("DENY")}>{t("b.ai.deny")}</button>}
          {canRevoke && <button type="button" className="v3-btn b-btn-sm" disabled={busy} onClick={() => void run("REVOKE")}>{t("b.ai.revoke")}</button>}
        </div></div>}>
      {a.mandatoryProhibition && <p className="b-banner t-body-small" role="note"><StatusBadge info={{ state: "deny", labelKey: "b.ai.prohibitedBadge", icon: "OctagonX" }} /> {t("b.ai.prohibited")}</p>}
      <KV rows={[
        { k: t("b.ai.f.digest"), v: <span className="b-digest"><span className="b-ellipsis">{r.action_digest}</span><CopyButton text={r.action_digest} label={t("b.ai.f.digest")} /></span>, mono: true },
        { k: t("b.ai.c.tool"), v: r.tool_id, mono: true }, { k: t("b.ai.c.revision"), v: r.tool_revision, mono: true }, { k: t("b.ai.c.principal"), v: r.principal_id, mono: true }, { k: t("b.ai.c.task"), v: r.task_id, mono: true },
        { k: t("b.ai.f.resource"), v: r.resource_scope, mono: true }, { k: t("b.ai.c.destination"), v: r.destination, mono: true }, { k: t("b.ai.c.dataClass"), v: r.data_classification }, { k: t("b.ai.f.sideEffect"), v: r.expected_side_effect },
        { k: t("b.ai.f.policy"), v: r.applicable_policy }, { k: t("b.ai.f.evidence"), v: a.evidenceIds.length ? a.evidenceIds.join(", ") : t("b.ai.f.noEvidence"), mono: a.evidenceIds.length > 0 }, { k: t("b.ai.c.created"), v: absoluteTime(locale, a.createdAt) }, { k: t("b.ai.c.expires"), v: absoluteTime(locale, a.expiresAt) }]} />
      <p className="t-caption v3-muted">{t("b.ai.digestNote")}</p>
    </Inspector>
  );
}

function TaskInspector({ x, onClose, revoke, locale }: { x: any; onClose: () => void; revoke: ReturnType<typeof useTasks>["revoke"]; locale: "en" | "vi" }) {
  const t = useT(); const toast = useToast(); const [dlg, setDlg] = useState(false); const [token, setToken] = useState(""); const [reason, setReason] = useState(""); const [err, setErr] = useState<React.ReactNode>(null); const [busy, setBusy] = useState(false);
  const b = x.budget || {}; const canRevoke = x.state === "ACTIVE" || x.state === "CREATED";
  const lim = useMemo(() => Object.entries(b), [b]);
  const go = async () => { setBusy(true); setErr(null); const res = await revoke(x.task_id, reason.trim() || "admin_revoked", token); setBusy(false); if (res.ok) { setDlg(false); setToken(""); toast.push(t("b.ai.recorded")); } else setErr(errorText(t, res.detail, res.status)); };
  const st: StateInfo = taskState(x.state);
  return (
    <Inspector label={t("b.ai.inspector")} onClose={onClose} title={<span className="v3-mono">{x.task_id}</span>} subtitle={<StatusBadge info={st} />}
      footer={canRevoke ? <button type="button" className="v3-btn b-btn-sm" data-variant="danger" onClick={() => { setDlg(true); setErr(null); }}>{t("b.ai.revokeTask")}</button> : undefined}>
      <p className="t-body">{x.objective_summary}</p>
      <Section title={t("b.ai.task.scope")}><KV rows={[
        { k: t("b.ai.c.agent"), v: x.agent_id, mono: true }, { k: t("b.ai.c.domains"), v: (x.allowed_domains || []).join(", ") || t("common.none"), mono: true }, { k: t("b.ai.task.origins"), v: (x.allowed_origins || []).join(", ") || t("common.none"), mono: true },
        { k: t("b.ai.task.methods"), v: (x.allowed_methods || []).join(", ") || t("common.none"), mono: true }, { k: t("b.ai.c.tools"), v: (x.allowed_tools || []).join(", ") || t("common.none"), mono: true }, { k: t("b.ai.task.actions"), v: (x.allowed_actions || []).join(", ") || t("common.none"), mono: true },
        { k: t("b.ai.c.maxData"), v: x.max_data_class }, { k: t("b.ai.c.expires"), v: absoluteTime(locale, toMs(x.expires_at)) }]} /></Section>
      <Section title={t("b.ai.task.limits")}><p className="t-caption v3-muted">{t("b.ai.task.limitsNote")}</p><KV rows={lim.map(([k, v]) => ({ k, v: String(v), mono: true }))} /></Section>
      <Section title={t("b.ai.task.delegation")}><KV rows={[{ k: t("b.ai.task.depth"), v: String(x.delegation_depth ?? 0) }, { k: t("b.ai.task.parent"), v: x.parent_task_id || t("common.none"), mono: true }, { k: t("b.ai.task.sigAlg"), v: x.signature_alg, mono: true }]} /></Section>
      <Dialog open={dlg} onClose={() => setDlg(false)} title={t("b.ai.revokeTask")} width={480}
        footer={<><button type="button" className="v3-btn" onClick={() => setDlg(false)}>{t("common.cancel")}</button><button type="button" className="v3-btn" data-variant="danger" disabled={busy} onClick={() => void go()}>{t("b.ai.revokeTask")}</button></>}>
        <p className="t-body-small v3-secondary">{t("b.ai.revokeExplain")}</p>
        <label className="t-label" htmlFor="b-rv-reason">{t("b.inbox.reason")}</label><input id="b-rv-reason" className="v3-input b-wide" value={reason} onChange={(e) => setReason(e.target.value)} />
        <TokenField id="b-rv-token" value={token} onChange={setToken} />{err && <p className="b-err t-caption" role="alert">{err}</p>}
      </Dialog>
    </Inspector>
  );
}
