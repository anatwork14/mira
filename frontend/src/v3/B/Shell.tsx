import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Command, Search, SlidersHorizontal } from "lucide-react";
import type { GroupId, PageId, PresetId, Proto, ShellProps } from "../types";
import { GROUPS, NAV, groupOf } from "../nav";
import { Icon } from "../components/NavIcon";
import { StatusBadge } from "../components/StatusBadge";
import { Dialog } from "../components/Dialog";
import { connectionState } from "../state";
import { t3 } from "../i18n";
import { useActivity } from "../data";
import { BShellContext, Kbd, emitBKey, GOTO_KEYS } from "./common";
import "./strings";
import "./b.css";

const GROUP_ICON: Record<GroupId, string> = { workspace: "LayoutDashboard", protection: "ShieldCheck", intelligence: "Network", system: "Settings" };
const PRESETS: PresetId[] = ["personal", "developer", "admin", "research"];
const isTyping = (el: EventTarget | null) => { const n = el as HTMLElement | null; if (!n) return false; const tag = n.tagName; return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || n.isContentEditable; };

export default function ShellB(p: ShellProps) {
  const { route, navigate, preset, setPreset, locale, setLocale, connection, retryConnection, proto, setProto, showProtoSwitch, children } = p;
  const t = useCallback((k: string, v?: Record<string, string | number>) => t3(locale, k, v), [locale]);
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const [listOpen, setListOpen] = useState(true); const [listW, setListW] = useState(280);
  const [palette, setPalette] = useState(false); const [help, setHelp] = useState(false); const [presetMenu, setPresetMenu] = useState(false);
  const [groupSel, setGroupSel] = useState<GroupId>(groupOf(route.page));
  useEffect(() => setGroupSel(groupOf(route.page)), [route.page]);
  const pendingG = useRef<number | null>(null);

  // ---- global keyboard (disabled while typing or while a dialog is open)
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((v) => !v); return; }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) return;
      // Esc still closes the inspector from inside its own inputs (e.g. the admin-token field); that also discards the in-memory token.
      if (isTyping(e.target)) { if (e.key === "Escape" && (e.target as HTMLElement).closest(".b-inspector")) { emitBKey("Escape"); (e.target as HTMLElement).blur(); } return; }
      const k = e.key;
      if (pendingG.current) { window.clearTimeout(pendingG.current); pendingG.current = null; const pg = GOTO_KEYS[k.toLowerCase()]; if (pg) { e.preventDefault(); navigate({ page: pg }); } return; }
      if (k === "g") { pendingG.current = window.setTimeout(() => { pendingG.current = null; }, 900); return; }
      if (k === "?") { e.preventDefault(); setHelp(true); return; }
      if (k === "[") { e.preventDefault(); setListOpen((v) => !v); return; }
      if (k === "j" || k === "k" || k === "Enter" || k === "Escape" || k === "r" || k === "f" || k === "o") { emitBKey(k as any); if (k === "j" || k === "k") e.preventDefault(); }
    };
    window.addEventListener("keydown", on); return () => window.removeEventListener("keydown", on);
  }, [navigate]);

  // ---- list-pane resize (drag or arrow keys on the separator)
  const drag = useRef<{ x: number; w: number } | null>(null);
  const onDown = (e: React.PointerEvent) => { drag.current = { x: e.clientX, w: listW }; (e.target as HTMLElement).setPointerCapture(e.pointerId); };
  const onMove = (e: React.PointerEvent) => { if (drag.current) setListW(Math.min(360, Math.max(240, drag.current.w + e.clientX - drag.current.x))); };
  const onUp = () => { drag.current = null; };
  const onSepKey = (e: React.KeyboardEvent) => { if (e.key === "ArrowLeft") { e.preventDefault(); setListW((w) => Math.max(240, w - 16)); } if (e.key === "ArrowRight") { e.preventDefault(); setListW((w) => Math.min(360, w + 16)); } };

  const pages = NAV.filter((n) => n.group === groupSel);
  const crumbGroup = t(`group.${groupOf(route.page)}`); const crumbPage = t(`nav.${route.page}`);
  const connInfo = connectionState(connection);
  const ctx = useMemo(() => ({ slot, listOpen }), [slot, listOpen]);

  return (
    <BShellContext.Provider value={ctx}>
      <a className="v3-skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>{t("shell.skip")}</a>
      <div className="b-app" style={{ ["--b-list-w" as any]: listOpen ? `${listW}px` : "0px" }}>
        {/* ---------------- icon rail */}
        <nav className="b-rail" aria-label={t("shell.navigation")}>
          <div className="b-rail__mark" aria-hidden="true">M</div>
          <ul className="b-rail__groups">
            {GROUPS.map((g) => (
              <li key={g}>
                <button type="button" className="b-railbtn" aria-label={t(`group.${g}`)} aria-current={groupOf(route.page) === g ? "page" : undefined} data-active={groupSel === g} data-tip={t(`group.${g}`)}
                  onClick={() => { setGroupSel(g); const first = NAV.find((n) => n.group === g); if (first && groupOf(route.page) !== g) navigate({ page: first.id }); }}>
                  <Icon name={GROUP_ICON[g]} size={20} />
                </button>
              </li>
            ))}
          </ul>
          <div className="b-rail__bottom">
            <button type="button" className="b-conn" data-state={connInfo.state} aria-label={t(connInfo.labelKey)} data-tip={t(connInfo.labelKey)} onClick={connection === "unreachable" ? retryConnection : undefined}>
              <span className="b-conn__dot" aria-hidden="true" />
            </button>
            <div className="b-menuwrap">
              <button type="button" className="b-railbtn" aria-haspopup="menu" aria-expanded={presetMenu} aria-label={`${t("preset.label")}: ${t(`preset.${preset}`)}`} data-tip={`${t("preset.label")}: ${t(`preset.${preset}`)}`} onClick={() => setPresetMenu((v) => !v)}>
                <SlidersHorizontal width={18} height={18} aria-hidden="true" />
              </button>
              {presetMenu && (
                <div className="b-menu" role="menu" aria-label={t("preset.label")} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); setPresetMenu(false); } }}>
                  {PRESETS.map((pr) => <button key={pr} type="button" role="menuitemradio" aria-checked={pr === preset} autoFocus={pr === preset} className="b-menuitem" onClick={() => { setPreset(pr); setPresetMenu(false); }}>{t(`preset.${pr}`)}</button>)}
                </div>
              )}
            </div>
            {showProtoSwitch && (
              <div className="v3-protoswitch b-proto" role="group" aria-label={t("shell.proto")}>
                {(["A", "B", "C"] as Proto[]).map((x) => <button key={x} type="button" aria-pressed={proto === x} onClick={() => setProto(x)}>{x}</button>)}
              </div>
            )}
          </div>
        </nav>

        {/* ---------------- list pane */}
        <aside className="b-listpane" aria-label={t(`group.${groupSel}`)} hidden={!listOpen}>
          <h2 className="b-listpane__title t-subsection">{t(`group.${groupSel}`)}</h2>
          <ul className="b-pages">
            {pages.map((n) => (
              <li key={n.id}><button type="button" className="b-pagebtn" aria-current={route.page === n.id || (n.id === "activity" && route.page === "investigation") ? "page" : undefined} onClick={() => navigate({ page: n.id as PageId })}><Icon name={n.icon} size={16} /><span>{t(n.labelKey)}</span></button></li>
            ))}
          </ul>
          <div className="b-ctxslot" ref={setSlot} />
          <div className="b-sep" role="separator" aria-orientation="vertical" aria-label={t("b.shell.resize")} aria-valuemin={240} aria-valuemax={360} aria-valuenow={listW} tabIndex={0} onKeyDown={onSepKey} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} />
        </aside>

        {/* ---------------- content */}
        <div className="b-main">
          <header className="b-toolbar" role="banner">
            <button type="button" className="v3-iconbtn" aria-label={t("b.shell.toggleList")} aria-pressed={listOpen} title={`${t("b.shell.toggleList")} [`} onClick={() => setListOpen((v) => !v)}><Icon name="Menu" size={16} /></button>
            <nav aria-label={t("b.shell.breadcrumb")} className="b-crumb t-caption v3-muted"><span>{crumbGroup}</span><span aria-hidden="true"> › </span><span aria-current="page" className="v3-secondary">{crumbPage}</span></nav>
            <div className="b-toolbar__right">
              {connection === "unreachable" && <><StatusBadge info={connInfo} /><button type="button" className="v3-btn b-btn-sm" onClick={retryConnection}>{t("common.retry")}</button></>}
              <div className="b-lang" role="group" aria-label={t("shell.language")}>
                {(["en", "vi"] as const).map((l) => <button key={l} type="button" aria-pressed={locale === l} onClick={() => setLocale(l)}>{l.toUpperCase()}</button>)}
              </div>
              <button type="button" className="b-searchfield" onClick={() => setPalette(true)} aria-label={t("shell.search")}>
                <Search width={14} height={14} aria-hidden="true" /><span className="b-searchfield__ph">{t("shell.search")}</span><Kbd><Command width={10} height={10} aria-hidden="true" />K</Kbd>
              </button>
              <button type="button" className="v3-iconbtn b-help" aria-label={t("b.shell.shortcuts")} title="?" onClick={() => setHelp(true)}>?</button>
            </div>
          </header>
          <main id="main" tabIndex={-1} className="b-content">{children}</main>
        </div>
      </div>

      {palette && <Palette onClose={() => setPalette(false)} onGo={(r) => { setPalette(false); navigate(r); }} t={t} />}
      <Dialog open={help} onClose={() => setHelp(false)} title={t("b.shell.shortcuts")} width={460}>
        <table className="b-shortcuts"><tbody>
          {([["j / k", "b.key.move"], ["Enter", "b.key.open"], ["Esc", "b.key.close"], ["r / f / o", "b.key.review"], ["g o", "b.key.goOverview"], ["g i", "b.key.goInbox"], ["g a", "b.key.goAi"], ["[", "b.key.list"], ["⌘K / Ctrl+K", "b.key.search"], ["?", "b.key.help"]] as const).map(([k, d]) => <tr key={k}><th scope="row"><Kbd>{k}</Kbd></th><td className="t-body-small">{t(d)}</td></tr>)}
        </tbody></table>
      </Dialog>
    </BShellContext.Provider>
  );
}

/** ⌘K palette: pages + recent hosts. Arrow keys / Enter / Escape; focus returns to the opener (Dialog focus trap). */
function Palette({ onClose, onGo, t }: { onClose: () => void; onGo: (r: any) => void; t: (k: string, v?: Record<string, string | number>) => string }) {
  const [q, setQ] = useState(""); const [sel, setSel] = useState(0); const inputRef = useRef<HTMLInputElement>(null);
  const act = useActivity(60);
  useEffect(() => { const id = window.requestAnimationFrame(() => inputRef.current?.focus()); return () => window.cancelAnimationFrame(id); }, []);
  const items = useMemo(() => {
    const pages = NAV.map((n) => ({ key: `p-${n.id}`, label: t(n.labelKey), hint: t(`group.${n.group}`), kind: "page" as const, route: { page: n.id } }));
    const seen = new Set<string>(); const hosts: typeof pages = [];
    for (const e of act.data || []) { if (seen.has(e.host)) continue; seen.add(e.host); hosts.push({ key: `h-${e.host}`, label: e.host, hint: t("b.palette.host"), kind: "page", route: { page: "activity", eventId: e.id } as any }); if (hosts.length >= 8) break; }
    const needle = q.trim().toLowerCase();
    return [...pages, ...hosts].filter((i) => !needle || i.label.toLowerCase().includes(needle) || i.hint.toLowerCase().includes(needle));
  }, [q, act.data, t]);
  useEffect(() => setSel(0), [q]);
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(items.length - 1, s + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
    else if (e.key === "Enter" && items[sel]) { e.preventDefault(); onGo(items[sel].route); }
  };
  return (
    <Dialog open onClose={onClose} title={t("shell.search")} width={560}>
      <input ref={inputRef} className="v3-input b-palette__input" role="combobox" aria-expanded="true" aria-controls="b-palette-list" aria-activedescendant={items[sel] ? `b-pal-${items[sel].key}` : undefined} aria-label={t("shell.searchPlaceholder")} placeholder={t("shell.searchPlaceholder")} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} />
      <ul id="b-palette-list" role="listbox" className="b-palette__list" aria-label={t("shell.search")}>
        {items.length === 0 && <li className="t-body-small v3-muted b-palette__empty">{t("b.palette.empty")}</li>}
        {items.map((i, n) => <li key={i.key} id={`b-pal-${i.key}`} role="option" aria-selected={n === sel} className="b-palette__item" onMouseEnter={() => setSel(n)} onClick={() => onGo(i.route)}><span className={i.hint === t("b.palette.host") ? "v3-mono" : "t-body-small"}>{i.label}</span><span className="t-caption v3-muted">{i.hint}</span></li>)}
      </ul>
    </Dialog>
  );
}
