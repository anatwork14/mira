import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://127.0.0.1:8088";
const SHOT_DIR = path.resolve("../reports/screenshots/v21");
fs.mkdirSync(SHOT_DIR, { recursive: true });

const ALL_THEMES = [
  "midnight",
  "arctic",
  "obsidian",
  "deep-ocean",
  "nordic",
  "aurora",
  "paper",
  "high-contrast",
];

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

    const t0 = performance.now();
    await page.goto(BASE, { waitUntil: "networkidle" });
    await page.getByText("Observed Flows").waitFor({ timeout: 10000 });
    timings.initial_load_ms = Math.round(performance.now() - t0);

    // 1. Test all 8 themes + measure theme switch latency
    const themeLatencies = [];
    for (let i = 0; i < ALL_THEMES.length; i++) {
      const th = ALL_THEMES[i];
      const ts0 = performance.now();
      await page.getByLabel("Color theme").selectOption(th);
      await page.waitForFunction((expected) => document.documentElement.dataset.theme === expected, th);
      themeLatencies.push(Math.round((performance.now() - ts0) * 10) / 10);
      await page.screenshot({ path: path.join(SHOT_DIR, `theme_0${i + 1}_${th}.png`), fullPage: true });
    }
    timings.theme_switch_ms = themeLatencies;

    // 2. Test localStorage persistence across reload (currently high-contrast)
    await page.reload({ waitUntil: "networkidle" });
    const persisted = await page.evaluate(() => document.documentElement.dataset.theme);
    if (persisted !== "high-contrast") errors.push(`Expected persisted theme high-contrast, got ${persisted}`);

    // Reset to midnight
    await page.getByLabel("Color theme").selectOption("midnight");

    // 3. Appearance Studio + Localization (en <-> vi) + Density + Chart Patterns
    await page.getByRole("button", { name: "Appearance", exact: true }).click();
    await page.getByText("Appearance Studio").waitFor();
    await page.getByLabel("Density").selectOption("compact");
    await page.getByLabel("Language").selectOption("vi");
    await page.getByText("Xưởng Giao Diện").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "v21_appearance_studio.png"), fullPage: true });
    await page.getByRole("button", { name: "Khôi phục mặc định" }).click();
    await page.getByText("Appearance Studio").waitFor();

    // 4. All 4 Workspace Presets + Customize Layout
    await page.getByRole("button", { name: "Overview", exact: true }).click();
    for (const p of ["personal", "admin", "research", "developer"]) {
      await page.getByLabel("Workspace preset").selectOption(p);
      await page.waitForTimeout(100);
    }
    await page.getByRole("button", { name: "Customize Layout" }).click();
    await page.getByText("Workspace Layout Controls (Keyboard Accessible)").waitFor();
    await page.getByRole("button", { name: "Restore Default Layout" }).click();

    // 5. Connected Investigation Workspace + Browser Back
    await page.getByRole("button", { name: "Investigation", exact: true }).click();
    await page.getByText("Connected Investigation Workspace").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "v21_investigation.png"), fullPage: true });
    await page.goBack();
    await page.getByText("Observed Flows").waitFor();

    // 6. Knowledge Graph in Aurora theme
    await page.getByLabel("Color theme").selectOption("aurora");
    await page.getByRole("button", { name: "Knowledge Graph", exact: true }).click();
    await page.getByText("Interactive Security Knowledge Graph").waitFor();
    await page.waitForTimeout(350);
    await page.screenshot({ path: path.join(SHOT_DIR, "v21_graph_aurora.png"), fullPage: true });
    await page.getByLabel("Color theme").selectOption("midnight");

    // 7. Lab 7th adaptive mode
    await page.getByRole("button", { name: "Lab & Inbox", exact: true }).click();
    await page.getByLabel("Retrieval mode").selectOption("adaptive");
    await page.getByRole("button", { name: "Run Retrieval", exact: true }).click();
    await page.getByText(/requested=adaptive/).waitFor({ timeout: 10000 });

    // 8. Responsive overflow + mobile drawer
    const overflow = {};
    for (const [w, h] of [[1280, 800], [1920, 1080], [768, 1024], [390, 844]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(120);
      overflow[`${w}x${h}`] = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    }
    timings.horizontal_overflow = overflow;
    await page.getByLabel("Toggle navigation menu").click();
    await page.getByLabel("Mobile navigation").waitFor();
    await page.screenshot({ path: path.join(SHOT_DIR, "v21_mobile_390x844.png"), fullPage: true });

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
