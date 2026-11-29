import React from "react";
import { Activity, Bot, Cpu, Globe, Inbox, LayoutDashboard, Network, Settings, ShieldCheck, Terminal, Search, Command, Menu, X, ChevronLeft, ChevronRight, ChevronDown, ChevronUp, Router, Sparkles, Ban, Copy, Check, ExternalLink, RotateCcw, ArrowRight, Languages } from "lucide-react";

export const ICONS: Record<string, React.ComponentType<any>> = { LayoutDashboard, Activity, Inbox, Bot, Globe, ShieldCheck, Network, Cpu, Settings, Terminal, Search, Command, Menu, X, ChevronLeft, ChevronRight, ChevronDown, ChevronUp, Router, Sparkles, Ban, Copy, Check, ExternalLink, RotateCcw, ArrowRight, Languages };
export function Icon({ name, size = 16 }: { name: string; size?: number }) { const I = ICONS[name] ?? Activity; return <I width={size} height={size} aria-hidden="true" focusable="false" />; }
