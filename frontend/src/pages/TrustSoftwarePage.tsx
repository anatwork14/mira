import React, { useEffect, useState } from "react";
import { api } from "../api";
import { DetailDrawer, EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/DesignSystem";

export default function TrustSoftwarePage() {
  const [trust, setTrust] = useState<any[]>([]);
  const [software, setSoftware] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [selected, setSelected] = useState<any>(null);

  const load = async () => {
    try {
      setErr("");
      const [tRes, sRes] = await Promise.all([api.trustProfiles(), api.softwareList()]);
      setTrust(tRes.profiles || []);
      setSoftware(sRes.software || []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load trust & software catalog");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (err) return <ErrorBanner error={err} onRetry={load} />;
  if (loading) return <LoadingSkeleton rows={6} />;

  const categories = Array.from(new Set(software.map((s) => s.category))).sort();
  const filteredSw = software.filter((s) => {
    if (catFilter && s.category !== catFilter) return false;
    if (!q.trim()) return true;
    const ql = q.toLowerCase();
    return `${s.name} ${s.software_id} ${s.publisher} ${s.category}`.toLowerCase().includes(ql);
  });

  return (
    <div className="space-y-6">
      {/* Observed Destination Trust Profiles */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <h3 className="text-sm font-semibold">Observed Destination Trust Profiles</h3>
        <p className="mt-0.5 text-xs text-[var(--text-muted)]">
          Dynamic Trust separates score, evidence coverage, and authorization. Single-source or unreviewed hosts remain explicitly UNKNOWN.
        </p>
        {trust.length === 0 ? (
          <div className="mt-3"><EmptyState title="No observed destination profiles yet" detail="Destinations observed by the proxy will appear here with evidence-backed trust status." /></div>
        ) : (
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            {trust.map((p) => (
              <div key={p.scope} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono font-medium">{p.scope}</span>
                  <StatusBadge status={p.status} />
                </div>
                <div className="mt-2 grid grid-cols-2 gap-1 text-[var(--text-muted)]">
                  <span>Score: {p.trust_score !== null ? p.trust_score.toFixed(1) : "UNKNOWN"}</span>
                  <span>Coverage: {(p.evidence_coverage * 100).toFixed(0)}%</span>
                  <span>KB rev: {p.knowledge_version}</span>
                  <span>Reason: {p.change_reason}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Reviewed Software Catalog */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold">Reviewed Software Catalog ({filteredSw.length} / {software.length})</h3>
            <p className="text-xs text-[var(--text-muted)]">Catalog inclusion means identity metadata only — never approved or safe by default.</p>
          </div>
          <div className="flex gap-2">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search software, publisher, ID..."
              aria-label="Search software catalog"
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs"
            />
            <select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} aria-label="Category filter" className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs">
              <option value="">All Categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
              <tr>
                <th className="px-3 py-2.5">Software</th>
                <th className="px-3 py-2.5">Publisher</th>
                <th className="px-3 py-2.5">Category</th>
                <th className="px-3 py-2.5">Reviewed Official URL</th>
                <th className="px-3 py-2.5">Authorization</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {filteredSw.slice(0, 60).map((sw) => (
                <tr key={sw.software_id} onClick={() => setSelected(sw)} className="cursor-pointer hover:bg-[var(--bg-elevated)]">
                  <td className="px-3 py-2 font-medium">{sw.name} <span className="font-mono text-[10px] text-[var(--text-muted)]">({sw.software_id})</span></td>
                  <td className="px-3 py-2">{sw.publisher}</td>
                  <td className="px-3 py-2">{sw.category}</td>
                  <td className="px-3 py-2 font-mono text-[11px]">{sw.official_url || <span className="text-[var(--text-muted)]">UNREVIEWED</span>}</td>
                  <td className="px-3 py-2"><StatusBadge status={sw.authorization || "UNKNOWN"} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <DetailDrawer open={!!selected} title={selected ? `Trust Passport — ${selected.name}` : ""} onClose={() => setSelected(null)}>
        {selected && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center gap-2">
              <StatusBadge status={selected.authorization || "UNKNOWN"} />
              <span className="font-mono text-[var(--text-muted)]">{selected.edition}</span>
            </div>
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1.5">
              <div><span className="text-[var(--text-muted)]">Canonical ID:</span> <span className="font-mono">{selected.software_id}</span></div>
              <div><span className="text-[var(--text-muted)]">Publisher:</span> {selected.publisher}</div>
              <div><span className="text-[var(--text-muted)]">Category:</span> {selected.category}</div>
              <div><span className="text-[var(--text-muted)]">Official Source:</span> {selected.official_url || "None reviewed (never inferred)"}</div>
              <div><span className="text-[var(--text-muted)]">Provenance:</span> {selected.source}</div>
              <div><span className="text-[var(--text-muted)]">Policy Approved:</span> {String(selected.approved)}</div>
            </div>
          </div>
        )}
      </DetailDrawer>
    </div>
  );
}
