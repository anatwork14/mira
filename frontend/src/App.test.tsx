// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import App from "./App";

afterEach(() => cleanup());

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            metrics: {
              observed_flows: 0,
              forwarded_requests: 0,
              delivered_responses: 0,
              blocked_requests: 0,
              withheld_responses: 0,
              warn_count: 0,
              model_invocations: 0,
              cache_hits: 0,
              db_size_bytes: 0,
              p50_latency_ms: 0,
              p95_latency_ms: 0,
            },
            events: [],
            cases: [],
            agents: [],
            knowledge_revision: 167,
            active_evidence_count: 167,
            embedded_evidence_count: 37,
            e5_status: "ready",
          }),
      })
    )
  );
});

describe("MIRA Intelligence Hub 2.0 Shell", () => {
  it("renders shell, mode switcher, and theme toggle", () => {
    render(<App />);
    expect(screen.getByText("MIRA Hub 2.0")).toBeTruthy();
    const modeSelect = screen.getByLabelText("Experience mode") as HTMLSelectElement;
    expect(modeSelect.value).toBe("developer");
    fireEvent.change(modeSelect, { target: { value: "personal" } });
    expect(modeSelect.value).toBe("personal");

    const themeBtn = screen.getByLabelText("Toggle color theme");
    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });
});
