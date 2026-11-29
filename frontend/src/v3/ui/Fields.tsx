import React, { useId } from "react";
interface FieldBase { label: string; hideLabel?: boolean; hint?: string; error?: string; }
function Field({ id, label, hideLabel, hint, error, children }: FieldBase & { id: string; children: React.ReactNode }) {
  return <div className="ui-field"><label htmlFor={id} className={hideLabel ? "v3-visually-hidden" : "ui-field__label t-label"}>{label}</label>{children}{hint && !error && <div id={`${id}-hint`} className="t-caption v3-muted">{hint}</div>}{error && <div id={`${id}-err`} role="alert" className="t-caption ui-field__error">{error}</div>}</div>;
}
const describe = (id: string, hint?: string, error?: string) => (error ? `${id}-err` : hint ? `${id}-hint` : undefined);
export type InputProps = FieldBase & Omit<React.InputHTMLAttributes<HTMLInputElement>, "className" | "id">;
export const Input = React.forwardRef<HTMLInputElement, InputProps>(function Input({ label, hideLabel, hint, error, ...rest }, ref) {
  const id = useId(); return <Field id={id} label={label} hideLabel={hideLabel} hint={hint} error={error}><input ref={ref} id={id} className="ui-input" aria-invalid={!!error || undefined} aria-describedby={describe(id, hint, error)} {...rest} /></Field>;
});
export type SelectProps = FieldBase & Omit<React.SelectHTMLAttributes<HTMLSelectElement>, "className" | "id"> & { options: { value: string; label: string }[] };
export function Select({ label, hideLabel, hint, error, options, ...rest }: SelectProps) {
  const id = useId(); return <Field id={id} label={label} hideLabel={hideLabel} hint={hint} error={error}><select id={id} className="ui-input" aria-invalid={!!error || undefined} aria-describedby={describe(id, hint, error)} {...rest}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></Field>;
}
export type SearchProps = Omit<InputProps, "type"> & { onSearch?: (q: string) => void };
export const Search = React.forwardRef<HTMLInputElement, SearchProps>(function Search({ onSearch, onKeyDown, ...rest }, ref) {
  return <Input ref={ref} type="search" {...rest} onKeyDown={(e) => { onKeyDown?.(e); if (e.key === "Enter") onSearch?.((e.target as HTMLInputElement).value); }} />;
});
export interface ToggleProps { label: string; checked: boolean; onChange: (v: boolean) => void; hint?: string; disabled?: boolean; }
/** Switch semantics (role=switch). */
export function Toggle({ label, checked, onChange, hint, disabled }: ToggleProps) {
  const id = useId(); return <div className="ui-toggle"><button id={id} type="button" role="switch" aria-checked={checked} disabled={disabled} className="ui-switch" data-on={checked} onClick={() => onChange(!checked)}><span /></button><label htmlFor={id} className="t-label">{label}</label>{hint && <span className="t-caption v3-muted">{hint}</span>}</div>;
}
export type CheckboxProps = FieldBase & Omit<React.InputHTMLAttributes<HTMLInputElement>, "className" | "id" | "type">;
export const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(function Checkbox({ label, hideLabel, hint, error, ...rest }, ref) {
  const id = useId(); return <div className="ui-check"><input ref={ref} id={id} type="checkbox" aria-invalid={!!error || undefined} aria-describedby={describe(id, hint, error)} {...rest} /><label htmlFor={id} className={hideLabel ? "v3-visually-hidden" : "t-label"}>{label}</label></div>;
});
