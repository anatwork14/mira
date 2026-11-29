import React from "react";
import { Info, TriangleAlert } from "lucide-react";
import { useT } from "../context";

export function EmptyState({ title, detail, action }: { title: string; detail?: string; action?: React.ReactNode }) {
  return <div className="v3-empty" role="status"><Info width={18} height={18} aria-hidden="true" /><div><div className="t-subsection">{title}</div>{detail && <p className="t-body-small v3-muted">{detail}</p>}{action}</div></div>;
}
export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const t = useT();
  return <div className="v3-error" role="alert"><TriangleAlert width={18} height={18} aria-hidden="true" /><div><div className="t-subsection">{t("common.error.load")}</div>{message && <p className="t-caption v3-muted v3-mono">{message}</p>}{onRetry && <button type="button" className="v3-btn" onClick={onRetry}>{t("common.retry")}</button>}</div></div>;
}
export function Loading({ rows = 4 }: { rows?: number }) {
  const t = useT();
  return <div className="v3-loading" role="status" aria-label={t("common.loading")}>{Array.from({ length: rows }).map((_, i) => <div key={i} className="v3-skel" />)}</div>;
}
/** Toast host: components call useToast().push(text). Role=status so screen readers announce it. */
export interface ToastApi { push: (text: string, kind?: "ok" | "error") => void; }
export const ToastContext = React.createContext<ToastApi>({ push: () => {} });
export const useToast = () => React.useContext(ToastContext);
export function ToastHost({ children }: { children: React.ReactNode }) {
  const [items, setItems] = React.useState<{ id: number; text: string; kind: string }[]>([]);
  const push = React.useCallback((text: string, kind: "ok" | "error" = "ok") => { const id = Date.now() + Math.random(); setItems((l) => [...l, { id, text, kind }]); window.setTimeout(() => setItems((l) => l.filter((x) => x.id !== id)), 5000); }, []);
  return <ToastContext.Provider value={{ push }}>{children}<div className="v3-toasts" role="status" aria-live="polite">{items.map((i) => <div key={i.id} className="v3-toast" data-kind={i.kind}>{i.text}</div>)}</div></ToastContext.Provider>;
}
