import React, { useCallback, useEffect, useMemo, useState } from "react";
import "./fonts.css";
import "./tokens.css";
import "./base.css";
import type { Locale, PresetId, Route } from "./types";
import direction from "./A";
import { V3Context } from "./context";
import { parseHash, routeToHash } from "./nav";
import { readLocale, readPreset, readScale, writeLocale, writePreset } from "./proto";
import { useConnection } from "./data";
import { LegacyPage, REDESIGNED } from "./LegacyPages";
import { Loading, ToastHost } from "./components/Feedback";
import { useTheme } from "../theme/ThemeContext";


export default function V3App() {
  const { prefs } = useTheme();
  const [preset, setPresetState] = useState<PresetId>(() => readPreset());
  const [locale, setLocaleState] = useState<Locale>(() => readLocale());
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const conn = useConnection();

  // Porcelain is the only design: data-proto="A" keys the tokens; the legacy `dark` class is removed so legacy `dark:` variants cannot leak.
  useEffect(() => { const el = document.documentElement; el.dataset.proto = "A"; el.classList.remove("dark"); el.lang = locale; }, [locale]);
  // Optional ?scale= for reviewers. ThemeProvider writes root font-size on prefs change, so re-apply after it.
  useEffect(() => { const s = readScale(); if (s === null) return; const id = window.requestAnimationFrame(() => { document.documentElement.style.fontSize = `${Math.round(16 * s * 100) / 100}px`; }); return () => window.cancelAnimationFrame(id); }, [prefs.textScale]);
  useEffect(() => { const on = () => setRoute(parseHash(window.location.hash)); window.addEventListener("hashchange", on); window.addEventListener("popstate", on); return () => { window.removeEventListener("hashchange", on); window.removeEventListener("popstate", on); }; }, []);

  const navigate = useCallback((r: Route) => { const h = routeToHash(r); if (window.location.hash !== h) window.history.pushState(null, "", h); setRoute(r); window.scrollTo?.({ top: 0 }); }, []);
  const setPreset = useCallback((p: PresetId) => { writePreset(p); setPresetState(p); }, []);
  const setLocale = useCallback((l: Locale) => { writeLocale(l); setLocaleState(l); }, []);
  const ctx = useMemo(() => ({ locale, preset, proto: "A" as const, navigate }), [locale, preset, navigate]);

  const { Shell, Overview, Activity, Investigation, Inbox, AiConnections } = direction;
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
          <Shell route={route} navigate={navigate} preset={preset} setPreset={setPreset} locale={locale} setLocale={setLocale} connection={conn.state} retryConnection={conn.retry} proto="A" setProto={() => {}} showProtoSwitch={false}>
            {body}
          </Shell>
        </div>
      </ToastHost>
    </V3Context.Provider>
  );
}
