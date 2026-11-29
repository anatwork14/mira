import React, { useId, useRef, type RefObject } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { useFocusTrap } from "./useFocusTrap";
import { useT } from "../context";

/** "Focus dialog" for decisions (approvals, revocation). Centered, modal, focus-trapped. */
export function Dialog({ open, onClose, title, width = 560, children, footer, initialFocusRef }: { open: boolean; onClose: () => void; title: React.ReactNode; width?: number; children: React.ReactNode; footer?: React.ReactNode; initialFocusRef?: RefObject<HTMLElement> }) {
  const ref = useRef<HTMLDivElement>(null); const id = useId(); const t = useT();
  useFocusTrap(ref, open, onClose, initialFocusRef);
  if (!open) return null;
  return createPortal(
    <div className="v3-overlay" data-kind="dialog" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} className="v3-dialog" role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1} style={{ width: `min(${width}px, calc(100vw - 32px))` }}>
        <header className="v3-dialog__head"><h2 id={id} className="t-section-title">{title}</h2><button type="button" className="v3-iconbtn" onClick={onClose} aria-label={t("common.close")}><X width={18} height={18} aria-hidden="true" /></button></header>
        <div className="v3-dialog__body">{children}</div>
        {footer && <footer className="v3-dialog__foot">{footer}</footer>}
      </div>
    </div>, document.body);
}
