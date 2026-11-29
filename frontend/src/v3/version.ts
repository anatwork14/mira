import pkgRaw from "../../package.json?raw";
/** Single version source: frontend/package.json. */
export const APP_VERSION: string = (() => { try { return JSON.parse(pkgRaw).version as string; } catch { return ""; } })();
