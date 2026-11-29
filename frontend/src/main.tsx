import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ThemeProvider } from "./theme/ThemeContext";
import { DEFAULT_APPEARANCE_PREFS } from "./theme/themes";
import "./index.css";
import { isV3Requested } from "./v3/proto";

// Hub V3 (Porcelain) is the default UI; ?legacy=1 shows the old Hub 2.1.
const V3App = React.lazy(() => import("./v3/V3App"));
const v3 = isV3Requested();

// Fresh install only: the legacy pages inside the Porcelain shell need a light legacy theme (charts/graph read legacy tokens).
// An existing stored appearance choice is never overridden.
if (v3) {
  try {
    const KEY = "mira.hub.appearance.v1";
    if (window.localStorage.getItem(KEY) === null) window.localStorage.setItem(KEY, JSON.stringify({ ...DEFAULT_APPEARANCE_PREFS, theme: "arctic" }));
  } catch { /* storage unavailable */ }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider>
      {v3 ? <React.Suspense fallback={null}><V3App /></React.Suspense> : <App />}
    </ThemeProvider>
  </React.StrictMode>
);
