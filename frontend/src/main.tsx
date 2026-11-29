import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ThemeProvider } from "./theme/ThemeContext";
import "./index.css";
import { isV3Requested } from "./v3/proto";

// Hub V3 prototypes are opt-in (?proto=A|B|C, ?v3=1, or a stored prototype choice); ?legacy=1 always forces the existing UI.
const V3App = React.lazy(() => import("./v3/V3App"));

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider>
      {isV3Requested() ? <React.Suspense fallback={null}><V3App /></React.Suspense> : <App />}
    </ThemeProvider>
  </React.StrictMode>
);
