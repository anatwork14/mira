import React from "react";
export interface ButtonProps extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "className"> { variant?: "primary" | "secondary" | "ghost" | "danger"; size?: "sm" | "md"; loading?: boolean; icon?: React.ReactNode; }
/** md = 32 px, sm = 28 px (target >= 24 px). `loading` disables and sets aria-busy. */
export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(function Button({ variant = "secondary", size = "md", loading, icon, children, disabled, type = "button", ...rest }, ref) {
  return <button ref={ref} type={type} className="ui-btn" data-variant={variant} data-size={size} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>{icon}{children}</button>;
});
export interface IconButtonProps extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "className" | "children"> { label: string; icon: React.ReactNode; size?: "sm" | "md"; }
export const IconButton = React.forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton({ label, icon, size = "md", type = "button", ...rest }, ref) {
  return <button ref={ref} type={type} className="ui-iconbtn" data-size={size} aria-label={label} title={label} {...rest}>{icon}</button>;
});
