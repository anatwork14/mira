import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import "./strings";
import "./c.css";
import type { ShellProps, NavItem, PageId, PresetId } from "../types";
import { GROUPS, NAV, groupOf } from "../nav";
import { t3 } from "../i18n";
import { Icon } from "../components/NavIcon";
import { StatusBadge } from "../components/StatusBadge";
import { connectionState } from "../state";
import { useRecentHosts } from "../data";
import { useFocusTrap } from "../components/useFocusTrap";
import { setActivityQuery } from "./util";

const PRESETS: PresetId[] = ["personal", "developer", "admin", "research"];

function Palette({ open, onClose, navigate, locale }: { open: boolean; onClose: () => void; navigate: ShellProps["navigate"]; locale: ShellProps["locale"] }) {
  const t = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const ref = useRef<HTMLDivElement>(null); const listId = useId(); const [q, setQ] = useState(""); const [idx, setIdx] = useState(0);
  const hosts = useRecentHosts();
  useFocusTrap(ref, open, onClose);
  useEffect(() => { if (open) { setQ(""); setIdx(0); } }, [open]);
  const items = useMemo(() => {
    const needle = q.trim().toLocaleLowerCase();
    const pages = NAV.filter((n) => !needle || `${t(n.labelKey)} ${t(n.descKey)}`.toLocaleLowerCase().includes(needle)).map((n) => ({ kind: "page" as const, key: `p-${n.id}`, label: t(n.labelKey), sub: t(n.descKey), icon: n.icon, run: () => navigate({ page: n.id }) }));
    const hs = hosts.filter((h) => !needle || h.toLocaleLowerCase().includes(needle)).map((h) => ({ kind: "host" as const, key: `h-${h}`, label: h, sub: t("c.shell.viewActivity", { host: h }), icon: "Activity", run: () => { setActivityQuery(h); navigate({ page: "activity" }); } }));
    return [...pages, ...hs];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, hosts, locale]);
  if (!open) return null;
  const choose = (i: number) => { const it = items[i]; if (it) { onClose(); it.run(); } };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setIdx((i) => Math.min(items.length - 1, i + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setIdx((i) => Math.max(0, i - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); choose(idx); }
  };
  return (
    <div className="v3-overlay c-palette-overlay" data-kind="dialog" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} className="v3-dialog c-palette" role="dialog" aria-modal="true" aria-label={t("c.shell.palette.label")} tabIndex={-1}>
        <div className="c-palette__input"><Icon name="Search" size={18} />
          <input autoFocus className="c-palette__field" role="combobox" aria-expanded="true" aria-controls={listId} aria-autocomplete="list" aria-activedescendant={items[idx] ? `${listId}-${idx}` : undefined} aria-label={t("c.shell.palette.label")}
            placeholder={t("c.shell.search")} value={q} onChange={(e) => { setQ(e.target.value); setIdx(0); }} onKeyDown={onKey} />
          <button type="button" className="v3-iconbtn" onClick={onClose} aria-label={t("common.close")}><Icon name="X" size={18} /></button></div>
        <ul id={listId} role="listbox" className="c-palette__list" aria-label={t("c.shell.palette.label")}>
          {items.length === 0 && <li className="c-palette__empty t-body-small v3-muted" role="presentation">{t("c.shell.palette.empty")}</li>}
          {items.map((it, i) => (
            <React.Fragment key={it.key}>
              {(i === 0 || items[i - 1].kind !== it.kind) && <li role="presentation" className="c-palette__group t-caption v3-muted">{it.kind === "page" ? t("c.shell.palette.pages") : t("c.shell.palette.hosts")}</li>}
              <li id={`${listId}-${i}`} role="option" aria-selected={i === idx} className="c-palette__item" data-active={i === idx} onMouseEnter={() => setIdx(i)} onClick={() => choose(i)}>
                <Icon name={it.icon} /><span className={it.kind === "host" ? "v3-mono" : "t-label"}>{it.label}</span><span className="t-caption v3-muted c-palette__sub">{it.sub}</span></li>
            </React.Fragment>))}
        </ul>
        <div className="c-palette__hint t-caption v3-muted">{t("c.shell.palette.hint")}</div>
      </div>
    </div>
  );
}

export default function ShellC({ route, navigate, preset, setPreset, locale, setLocale, connection, retryConnection, proto, setProto, showProtoSwitch, children }: ShellProps) {
  const t = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const group = groupOf(route.page);
  const [sectionsOpen, setSectionsOpen] = useState<boolean>(() => (typeof window === "undefined" ? true : window.innerWidth >= 900));
  const [paletteOpen, setPaletteOpen] = useState(false);
  useEffect(() => { const on = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPaletteOpen((v) => !v); } }; window.addEventListener("keydown", on); return () => window.removeEventListener("keydown", on); }, []);
  const groupItems = NAV.filter((n) => n.group === group);
  const activeId: PageId = route.page === "investigation" ? "activity" : route.page;
  const conn = connectionState(connection);
  return (
    <div className="c-shell">
      <a className="v3-skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>{t("shell.skip")}</a>
      <header className="c-topbar">
        <div className="c-brand"><span className="c-brand__mark" aria-hidden="true">M</span><span className="t-subsection">MIRA</span></div>
        <nav className="c-tabs" aria-label={t("c.shell.groups")}>
          {GROUPS.map((g) => { const first = NAV.find((n) => n.group === g)!; return (
            <button key={g} type="button" className="c-tab" aria-current={g === group ? "page" : undefined} onClick={() => navigate({ page: first.id })}>{t(`group.${g}`)}</button>); })}
        </nav>
        <div className="c-top-right">
          <button type="button" className="c-search" onClick={() => setPaletteOpen(true)} aria-haspopup="dialog" aria-label={`${t("c.shell.search")} ⌘K`}>
            <Icon name="Search" /><span className="c-search__text">{t("c.shell.search")}</span><kbd className="c-kbd">⌘K</kbd></button>
          <span className="c-conn" role="status" aria-label={t("c.shell.statusLabel")}><StatusBadge info={conn} />{connection === "unreachable" && <button type="button" className="v3-btn c-conn__retry" onClick={retryConnection}>{t("common.retry")}</button>}</span>
          <label className="c-field"><span className="v3-visually-hidden">{t("preset.label")}</span>
            <select className="v3-select c-preset" value={preset} onChange={(e) => setPreset(e.target.value as PresetId)} aria-label={t("preset.label")}>{PRESETS.map((p) => <option key={p} value={p}>{t(`preset.${p}`)}</option>)}</select></label>
          <div className="c-seg" role="group" aria-label={t("c.shell.lang")}>{(["en", "vi"] as const).map((l) => <button key={l} type="button" aria-pressed={locale === l} onClick={() => setLocale(l)}>{l.toUpperCase()}</button>)}</div>
          {showProtoSwitch && <div className="v3-protoswitch" role="group" aria-label={t("shell.proto")}>{(["A", "B", "C"] as const).map((p) => <button key={p} type="button" aria-pressed={proto === p} onClick={() => setProto(p)}>{p}</button>)}</div>}
        </div>
      </header>
      <div className="c-body" data-sections={sectionsOpen ? "open" : "closed"}>
        {sectionsOpen && (
          <aside className="c-sections" aria-label={t("c.shell.sections")}><div className="c-sections__sticky">
            <div className="c-sections__head"><span className="t-caption v3-muted">{t(`group.${group}`)}</span>
              <button type="button" className="v3-iconbtn" onClick={() => setSectionsOpen(false)} aria-label={t("c.shell.hideSections")} aria-expanded="true"><Icon name="ChevronLeft" size={18} /></button></div>
            <nav aria-label={t("shell.navigation")}><ul className="c-sections__list">
              {groupItems.map((n: NavItem) => (<li key={n.id}><button type="button" className="c-section-item" aria-current={n.id === activeId ? "page" : undefined} onClick={() => navigate({ page: n.id })}>
                <Icon name={n.icon} /><span><span className="t-label c-section-item__name">{t(n.labelKey)}</span><span className="t-caption v3-muted c-section-item__desc">{t(n.descKey)}</span></span></button></li>))}
            </ul></nav>
          </div></aside>)}
        <main id="main" className="c-main" tabIndex={-1}>
          <div className="c-container">
            {!sectionsOpen && <button type="button" className="v3-btn c-showsections" onClick={() => setSectionsOpen(true)} aria-expanded="false"><Icon name="ChevronRight" />{t("c.shell.showSections")}</button>}
            {children}
          </div>
        </main>
      </div>
      <Palette open={paletteOpen} onClose={() => setPaletteOpen(false)} navigate={navigate} locale={locale} />
    </div>
  );
}
