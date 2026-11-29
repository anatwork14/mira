import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://127.0.0.1:8088";
const SHOT_DIR = path.resolve("../reports/screenshots");
fs.mkdirSync(SHOT_DIR, { recursive: true });

async function main() {
  const browser = await chromium.launch({ headless: true });
  const errors = [];
  const timings = {};

  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();
    page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(`console.error: ${msg.text()}`);
    });

    // 1. Load Overview (Dark, Developer Mode)
    const t0 = performance.now();
    await page.goto(BASE, { waitUntil: "networkidle" });
    await page.getByText("Observed Flows").waitFor({ timeout: 10000 });
    timings.initial_load_ms = Math.round(performance.now() - t0);
    await page.screenshot({ path: path.join(SHOT_DIR, "01_overview_dark_dev.png"), fullPage: true });

    // 2. Switch to Personal Mode & Light Theme
    await page.getByLabel("Experience mode").selectOption("personal");
    await page.getByText(/Protection Active/i).waitFor();
    await page.getByLabel("Toggle color theme").click();
    await page.screenshot({ path: path.join(SHOT_DIR, "02_overview_light_personal.png"), fullPage: true });
    await page.getByLabel("Toggle color theme").click();
    await page.getByLabel("Experience mode").selectOption("developer");

    // 3. Live Activity -> Event Detail -> Request Trace (Connected Journey QA03)
    const tNav = performance.now();
    await page.getByRole("button", { name: "Live Activity", exact: true }).click();
    await page.locator("tbody tr").first().waitFor({ timeout: 10000 });
    timings.activity_nav_ms = Math.round(performance.now() - tNav);
    await page.screenshot({ path: path.join(SHOT_DIR, "03_activity_dark.png"), fullPage: true });

    await page.locator("tbody tr").first().click();
    await page.getByRole("dialog").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "04_event_drawer.png"), fullPage: true });
    await page.getByRole("button", { name: "Inspect Request Trace", exact: true }).click();
    await page.getByText("End-to-End Request Trace Waterfall").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "05_trace_temporal.png"), fullPage: true });

    // 4. Knowledge Graph
    await page.getByRole("button", { name: "Knowledge Graph", exact: true }).click();
    await page.getByText("Interactive Security Knowledge Graph").waitFor();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(SHOT_DIR, "06_knowledge_graph.png"), fullPage: true });

    // 5. Trust & Software Explorer
    await page.getByRole("button", { name: "Trust & Software", exact: true }).click();
    await page.getByText("Reviewed Software Catalog").waitFor();
    await page.getByLabel("Search software catalog").fill("python");
    await page.screenshot({ path: path.join(SHOT_DIR, "07_trust_software.png"), fullPage: true });

    // 6. Logs & AI Metrics
    await page.getByRole("button", { name: "Logs & AI Metrics", exact: true }).click();
    await page.getByText("Structured Log Explorer").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "08_logs_ai_metrics.png"), fullPage: true });

    // 7. Lab & Inbox (test 7th adaptive mode + sandbox + simulator)
    await page.getByRole("button", { name: "Lab & Inbox", exact: true }).click();
    await page.getByText("Retrieval Playground").waitFor();
    await page.getByLabel("Retrieval mode").selectOption("adaptive");
    await page.getByRole("button", { name: "Run Retrieval", exact: true }).click();
    await page.getByText(/requested=adaptive/).waitFor({ timeout: 10000 });
    await page.getByRole("button", { name: "Evaluate Synthetic", exact: true }).click();
    await page.getByRole("button", { name: "Run Non-Mutating Sim", exact: true }).click();
    await page.screenshot({ path: path.join(SHOT_DIR, "09_lab_inbox.png"), fullPage: true });

    // 8. Agents & Admin + Administrator mode + Command Palette (Cmd+K)
    await page.getByLabel("Experience mode").selectOption("admin");
    await page.getByRole("button", { name: "Agents & Admin", exact: true }).click();
    await page.getByText("Agent Assurance & Governance Control Plane").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "10_agents_admin.png"), fullPage: true });
    await page.getByLabel("Experience mode").selectOption("developer");

    await page.keyboard.press("Control+k");
    await page.getByText("Navigate Workspace").waitFor();
    await page.keyboard.press("Escape");

    // 9. Responsive Viewports (1280x800, 1920x1080, 768x1024, 390x844 mobile)
    const overflow = {};
    for (const [w, h] of [[1280, 800], [1920, 1080], [768, 1024], [390, 844]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(150);
      overflow[`${w}x${h}`] = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    }
    timings.horizontal_overflow = overflow;
    await page.getByLabel("Toggle navigation menu").click();
    await page.getByLabel("Mobile navigation").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "11_mobile_390x844.png"), fullPage: true });

    const metrics = await page.evaluate(() => {
      const nav = performance.getEntriesByType("navigation")[0];
      return {
        dom_interactive_ms: nav ? Math.round(nav.domInteractive) : null,
        load_event_ms: nav ? Math.round(nav.loadEventEnd) : null,
        js_heap_mb: performance.memory ? Math.round((performance.memory.usedJSHeapSize / 1048576) * 10) / 10 : null,
      };
    });

    console.log(JSON.stringify({ status: errors.length === 0 ? "PASS" : "FAIL", errors, timings, browser_metrics: metrics }, null, 2));
    if (errors.length > 0) process.exit(1);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
