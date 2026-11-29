import React, { useEffect, useState } from "react";
import "./a.css";
import "./strings";
import type { ShellProps, GroupId, PresetId } from "../types";
import { GROUPS, NAV, groupOf } from "../nav";
import { Icon } from "../components/NavIcon";
import { StatusBadge } from "../components/StatusBadge";
import { connectionState } from "../state";
import { t3 } from "../i18n";
import { Palette } from "./Palette";

const K_COLLAPSED = "mira.hub.v3.A.sidebar.collapsed";
const read = () => { try { return window.localStorage.getItem(K_COLLAPSED) === "1"; } catch { return false; } };

/** Porcelain shell: grouped sidebar (232 / 64 px) + content column (max 1120 px). The 56 px header is a Tauri drag region; its buttons opt out by being interactive elements (verify-native). */
export default function ShellA({ children, route, navigate, preset, setPreset, locale, setLocale, connection, retryConnection, proto, setProto, showProtoSwitch }: ShellProps) {
  const t = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const [collapsed, setCollapsed] = useState(read); const [palette, setPalette] = useState(false);
  useEffect(() => { try { window.localStorage.setItem(K_COLLAPSED, collapsed ? "1" : "0"); } catch { /* ignore */ } }, [collapsed]);
  useEffect(() => {
    const on = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((v) => !v); } };
    window.addEventListener("keydown", on); return () => window.removeEventListener("keydown", on);
  }, []);
  const group = groupOf(route.page); const current = NAV.find((n) => n.id === route.page);
  const pageLabel = route.page === "investigation" ? t("nav.investigation") : current ? t(current.labelKey) : "";
  const conn = connectionState(connection);
  return (
    <div className="a-shell" data-collapsed={collapsed ? "true" : undefined}>
      <a className="v3-skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>{t("shell.skip")}</a>
      <aside className="a-sidebar" aria-label={t("shell.navigation")}>
        <div className="a-sidebar__top">
          <div className="a-brand"><span className="a-brand__mark" aria-hidden="true">M</span>{!collapsed && <div><div className="t-subsection">MIRA</div><div className="t-caption v3-muted">Hub 3 · A</div></div>}</div>
          <button type="button" className="v3-iconbtn" aria-expanded={!collapsed} aria-label={collapsed ? t("a.nav.expand") : t("a.nav.collapse")} onClick={() => setCollapsed((v) => !v)}><Icon name={collapsed ? "ChevronRight" : "ChevronLeft"} size={18} /></button>
        </div>
        <nav className="a-nav">
          {GROUPS.map((g: GroupId) => (
            <div key={g} className="a-nav__group" role="group" aria-labelledby={`a-g-${g}`}>
              <div id={`a-g-${g}`} className="a-nav__heading t-caption v3-muted" data-collapsed={collapsed ? "true" : undefined}>{t(`group.${g}`)}</div>
              {NAV.filter((n) => n.group === g).map((n) => {
                const active = route.page === n.id || (n.id === "activity" && route.page === "investigation");
                return (
                  <button key={n.id} type="button" className="a-nav__item" aria-current={active ? "page" : undefined} title={collapsed ? t(n.labelKey) : undefined} onClick={() => navigate({ page: n.id })}>
                    <Icon name={n.icon} size={18} />{!collapsed && <span className="t-body-small">{t(n.labelKey)}</span>}{collapsed && <span className="v3-visually-hidden">{t(n.labelKey)}</span>}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>
        <div className="a-sidebar__foot">
          {!collapsed ? (
            <>
              <div className="a-conn" role="status"><StatusBadge info={conn} />{connection === "unreachable" && <button type="button" className="v3-btn a-conn__retry" onClick={retryConnection}>{t("common.retry")}</button>}</div>
              <label className="a-field"><span className="t-caption v3-muted">{t("preset.label")}</span>
                <select className="v3-select" value={preset} onChange={(e) => setPreset(e.target.value as PresetId)}>
                  {(["personal", "developer", "admin", "research"] as PresetId[]).map((p) => <option key={p} value={p}>{t(`preset.${p}`)}</option>)}
                </select></label>
              <div className="a-field"><span className="t-caption v3-muted" id="a-lang">{t("shell.language")}</span>
                <div className="v3-protoswitch" role="group" aria-labelledby="a-lang">{(["en", "vi"] as const).map((l) => <button key={l} type="button" aria-pressed={locale === l} onClick={() => setLocale(l)}>{l.toUpperCase()}</button>)}</div></div>
              {showProtoSwitch && <div className="a-field"><span className="t-caption v3-muted" id="a-proto">{t("shell.proto")}</span>
                <div className="v3-protoswitch" role="group" aria-labelledby="a-proto">{(["A", "B", "C"] as const).map((p) => <button key={p} type="button" aria-pressed={proto === p} onClick={() => setProto(p)}>{p}</button>)}</div></div>}
            </>
          ) : (<div className="a-conn" role="status" title={t(conn.labelKey)}><StatusBadge info={conn} iconOnly /></div>)}
        </div>
      </aside>
      <div className="a-column">
        <header className="a-header" data-tauri-drag-region>
          <nav aria-label={t("a.breadcrumb")} className="t-caption v3-muted a-crumbs">{t(`group.${group}`)} <span aria-hidden="true">/</span> <span aria-current="page">{pageLabel}</span></nav>
          <button type="button" className="v3-btn a-searchbtn" onClick={() => setPalette(true)} aria-haspopup="dialog"><Icon name="Search" size={16} /><span>{t("shell.search")}</span><kbd className="t-caption v3-muted">⌘K</kbd></button>
        </header>
        <main id="main" tabIndex={-1} className="a-main">{children}</main>
      </div>
      <Palette open={palette} onClose={() => setPalette(false)} navigate={navigate} />
    </div>
  );
}
