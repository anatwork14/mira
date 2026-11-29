import React, { useId, useRef } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { useFocusTrap } from "./useFocusTrap";
import { useT } from "../context";

/** Side drawer (modal, focus-trapped). Width via the `width` prop (A: 520 / 640). Motion is a fade under reduced motion (see base.css). */
export function Drawer({ open, onClose, title, width = 520, children, footer, side = "right" }: { open: boolean; onClose: () => void; title: React.ReactNode; width?: number; children: React.ReactNode; footer?: React.ReactNode; side?: "right" | "left" }) {
  const ref = useRef<HTMLDivElement>(null); const id = useId(); const t = useT();
  useFocusTrap(ref, open, onClose);
  if (!open) return null;
  return createPortal(
    <div className="v3-overlay" data-kind="drawer" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} className="v3-drawer" data-side={side} role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1} style={{ width: `min(${width}px, 100vw)` }}>
        <header className="v3-drawer__head"><h2 id={id} className="t-section-title">{title}</h2><button type="button" className="v3-iconbtn" onClick={onClose} aria-label={t("common.close")}><X width={18} height={18} aria-hidden="true" /></button></header>
        <div className="v3-drawer__body">{children}</div>
        {footer && <footer className="v3-drawer__foot">{footer}</footer>}
      </div>
    </div>, document.body);
}
