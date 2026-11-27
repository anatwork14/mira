import React, { useEffect, useRef, useState } from "react";
import cytoscape from "cytoscape";
import { api } from "../api";
import { EmptyState, ErrorBanner, StatusBadge } from "../components/DesignSystem";

export default function KnowledgeGraphPage() {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const [graph, setGraph] = useState<any>(null);
  const [q, setQ] = useState("");
  const [selectedEdge, setSelectedEdge] = useState<any>(null);
  const [err, setErr] = useState("");

  const loadGraph = async (params: { node?: string; q?: string }) => {
    try {
      setErr("");
      const res = await api.knowledgeGraph({ ...params, max_nodes: 35 });
      setGraph(res);
    } catch (e: any) {
      setErr(e?.message || "Failed to load Knowledge Graph");
    }
  };

  useEffect(() => {
    loadGraph({});
  }, []);

  useEffect(() => {
    if (!containerRef.current || !graph) return;
    if (cyRef.current) cyRef.current.destroy();
    const elements = [
      ...(graph.nodes || []).map((n: any) => ({
        data: { id: n.id, label: n.label, kind: n.kind },
      })),
      ...(graph.edges || []).map((e: any, idx: number) => ({
        data: { id: `e-${idx}`, source: e.source, target: e.target, relation: e.relation, raw: e },
      })),
    ];
    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: "node",
          style: {
            "background-color": "#0d9488",
            label: "data(label)",
            color: "#e2e8f0",
            "font-size": 10,
            "text-valign": "bottom",
            "text-margin-y": 4,
            width: 24,
            height: 24,
          },
        },
        {
          selector: 'node[kind="publisher"]',
          style: { "background-color": "#6366f1" },
        },
        {
          selector: 'node[kind="url"]',
          style: { "background-color": "#10b981" },
        },
        {
          selector: "edge",
          style: {
            width: 1.5,
            "line-color": "#475569",
            "target-arrow-color": "#475569",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            label: "data(relation)",
            "font-size": 8,
            color: "#94a3b8",
          },
        },
      ],
      layout: { name: "cose", animate: false },
    });
    cy.on("tap", "node", (evt) => {
      const nid = evt.target.id();
      loadGraph({ node: nid });
    });
    cy.on("tap", "edge", (evt) => {
      setSelectedEdge(evt.target.data("raw"));
    });
    cyRef.current = cy;
    return () => cy.destroy();
  }, [graph]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <div>
          <h3 className="text-sm font-semibold">Interactive Security Knowledge Graph</h3>
          <p className="text-xs text-[var(--text-muted)]">
            Bounded neighborhood view (max 35 nodes). Click any node to expand neighbors, or click an edge to inspect provenance.
          </p>
        </div>
        <div className="flex gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search node (e.g. python, Microsoft)..."
            aria-label="Search knowledge graph"
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs"
          />
          <button onClick={() => loadGraph({ q })} className="rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500">
            Search
          </button>
          <button onClick={() => { setQ(""); loadGraph({}); }} className="rounded-lg border border-[var(--border-subtle)] px-3 py-1.5 text-xs hover:bg-[var(--bg-elevated)]">
            Reset
          </button>
        </div>
      </div>

      {err && <ErrorBanner error={err} />}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3">
          {graph && graph.nodes?.length === 0 ? (
            <EmptyState title="No graph edges matched" detail="Try searching for 'python', 'vscode', or 'Microsoft'." />
          ) : (
            <div ref={containerRef} className="h-[460px] w-full rounded-lg bg-[#070d19]" />
          )}
        </div>
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 text-xs space-y-3">
          <h4 className="text-sm font-semibold">Evidence & Provenance Inspector</h4>
          <div className="text-[var(--text-muted)]">
            KB Revision: <span className="font-mono text-[var(--text-primary)]">{graph?.knowledge_version ?? "-"}</span> · Nodes: {graph?.nodes?.length ?? 0} · Edges: {graph?.edges?.length ?? 0}
          </div>
          {selectedEdge ? (
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-2">
              <StatusBadge status={selectedEdge.verified ? "EXECUTED" : "UNKNOWN"} />
              <div><span className="text-[var(--text-muted)]">Source:</span> <span className="font-mono">{selectedEdge.source}</span></div>
              <div><span className="text-[var(--text-muted)]">Relation:</span> <span className="font-mono text-teal-400">{selectedEdge.relation}</span></div>
              <div><span className="text-[var(--text-muted)]">Target:</span> <span className="font-mono">{selectedEdge.target}</span></div>
              <div><span className="text-[var(--text-muted)]">Evidence ID:</span> <span className="font-mono">{selectedEdge.evidence_id}</span></div>
              <div><span className="text-[var(--text-muted)]">Provenance:</span> {selectedEdge.provenance}</div>
            </div>
          ) : (
            <EmptyState title="No edge selected" detail="Click any relationship edge in the graph to inspect its evidence ID, verification state, and source." />
          )}
        </div>
      </div>
    </div>
  );
}
