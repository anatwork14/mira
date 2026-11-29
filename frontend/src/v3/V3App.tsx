import React, { useCallback, useEffect, useMemo, useState } from "react";
import "./fonts.css";
import "./tokens.css";
import "./base.css";
import type { Direction, Locale, PresetId, Proto, Route } from "./types";
import { V3Context } from "./context";
import { parseHash, routeToHash } from "./nav";
import { readLocale, readPreset, readProto, readScale, showProtoSwitch, writeLocale, writePreset, writeProto } from "./proto";
import { useConnection } from "./data";
import { LegacyPage, REDESIGNED } from "./LegacyPages";
import { Loading, ToastHost } from "./components/Feedback";
import { useTheme } from "../theme/ThemeContext";

const LOADERS: Record<Proto, () => Promise<{ default: Direction }>> = { A: () => import("./A"), B: () => import("./B"), C: () => import("./C") };

export default function V3App() {
  const { prefs } = useTheme();
  const [proto, setProtoState] = useState<Proto>(() => readProto());
  const [preset, setPresetState] = useState<PresetId>(() => readPreset());
  const [locale, setLocaleState] = useState<Locale>(() => readLocale());
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const [dir, setDir] = useState<Direction | null>(null);
  const conn = useConnection();

  // data-proto drives every token; the legacy `dark` class is reset so legacy Tailwind `dark:` variants cannot leak into light directions.
  useEffect(() => { const el = document.documentElement; el.dataset.proto = proto; el.classList.toggle("dark", proto === "B"); el.lang = locale; }, [proto, locale]);
  useEffect(() => { let alive = true; setDir(null); LOADERS[proto]().then((m) => alive && setDir(m.default)); return () => { alive = false; }; }, [proto]);
  // Optional ?scale= for reviewers. ThemeProvider writes root font-size on prefs change, so re-apply after it.
  useEffect(() => { const s = readScale(); if (s === null) return; const id = window.requestAnimationFrame(() => { document.documentElement.style.fontSize = `${Math.round(16 * s * 100) / 100}px`; }); return () => window.cancelAnimationFrame(id); }, [prefs.textScale, proto]);
  useEffect(() => { const on = () => setRoute(parseHash(window.location.hash)); window.addEventListener("hashchange", on); window.addEventListener("popstate", on); return () => { window.removeEventListener("hashchange", on); window.removeEventListener("popstate", on); }; }, []);

  const navigate = useCallback((r: Route) => { const h = routeToHash(r); if (window.location.hash !== h) window.history.pushState(null, "", h); setRoute(r); window.scrollTo?.({ top: 0 }); }, []);
  const setProto = useCallback((p: Proto) => { writeProto(p); setProtoState(p); const u = new URL(window.location.href); if (u.searchParams.has("proto")) { u.searchParams.set("proto", p); window.history.replaceState(null, "", u.toString()); } }, []);
  const setPreset = useCallback((p: PresetId) => { writePreset(p); setPresetState(p); }, []);
  const setLocale = useCallback((l: Locale) => { writeLocale(l); setLocaleState(l); }, []);
  const ctx = useMemo(() => ({ locale, preset, proto, navigate }), [locale, preset, proto, navigate]);

  if (!dir) return <div className="v3-root" style={{ padding: 32 }}><Loading rows={6} /></div>;
  const { Shell, Overview, Activity, Investigation, Inbox, AiConnections } = dir;
  const pageProps = { navigate, preset, locale };
  let body: React.ReactNode;
  switch (route.page) {
    case "overview": body = <Overview {...pageProps} />; break;
    case "inbox": body = <Inbox {...pageProps} caseId={route.caseId} />; break;
    case "investigation": body = <Investigation {...pageProps} eventId={route.eventId} />; break;
    case "ai": body = <AiConnections {...pageProps} />; break;
    case "activity": body = <Activity {...pageProps} eventId={route.eventId} />; break;
    default: body = <LegacyPage page={route.page} navigate={navigate} />;
  }
  void REDESIGNED;
  return (
    <V3Context.Provider value={ctx}>
      <ToastHost>
        <div className="v3-root">
          <Shell route={route} navigate={navigate} preset={preset} setPreset={setPreset} locale={locale} setLocale={setLocale} connection={conn.state} retryConnection={conn.retry} proto={proto} setProto={setProto} showProtoSwitch={showProtoSwitch()}>
            {body}
          </Shell>
        </div>
      </ToastHost>
    </V3Context.Provider>
  );
}
