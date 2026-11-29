import { useEffect, type RefObject } from "react";
const FOCUSABLE = 'a[href],button:not([disabled]),textarea:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])';

/** APG dialog behaviour: focus moves in on open, Tab/Shift+Tab are trapped, Escape closes, focus returns to the opener. */
export function useFocusTrap(ref: RefObject<HTMLElement>, open: boolean, onClose: () => void, initialFocusRef?: RefObject<HTMLElement>) {
  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement as HTMLElement | null; const root = ref.current; if (!root) return;
    const visible = (el: HTMLElement) => { if (el.closest("[hidden],[inert]")) return false; const cs = window.getComputedStyle(el); return cs.display !== "none" && cs.visibility !== "hidden"; };
    const items = () => Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(visible);
    (initialFocusRef?.current ?? items()[0] ?? root).focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.stopPropagation(); onClose(); return; }
      if (e.key !== "Tab") return;
      const els = items(); if (els.length === 0) { e.preventDefault(); root.focus(); return; }
      const first = els[0], last = els[els.length - 1], act = document.activeElement;
      if (e.shiftKey && (act === first || !root.contains(act))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && (act === last || !root.contains(act))) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKey, true);
    return () => { document.removeEventListener("keydown", onKey, true); opener?.focus?.(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
}
