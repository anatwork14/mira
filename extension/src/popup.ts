declare const chrome: any;

function setText(id: string, val: string) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

async function init() {
  if (typeof chrome === "undefined" || !chrome.tabs) return;
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs: any[]) => {
    const rawUrl = tabs?.[0]?.url || "";
    let origin = rawUrl;
    try {
      origin = new URL(rawUrl).origin;
    } catch {
      origin = rawUrl || "unknown";
    }
    setText("origin", origin);
    chrome.runtime.sendMessage({ type: "ASSESS_ORIGIN", origin }, (res: any) => {
      if (!res) {
        setText("conn", "Not connected");
        return;
      }
      // Honest connection wording: "Connected" only when the assessment actually came from MIRA Desktop.
      setText("conn", res.status === "disconnected" ? "Not connected" : res.status === "unsupported" ? "Not contacted (page type not covered)" : "Connected");
      setText("status", res.trustStatus || "UNKNOWN");
      setText("score", res.trustScore !== null ? String(res.trustScore) : "N/A");
      setText("cov", res.evidenceCoverage || "NONE");
      setText("rev", res.knowledgeRevision !== null ? String(res.knowledgeRevision) : "-");
      setText("advice", res.recommendedAction || "");
    });
  });

  document.getElementById("open-desktop")?.addEventListener("click", () => {
    chrome.tabs.create({ url: "http://127.0.0.1:8088/#tab=platform" });
  });
}

init();
