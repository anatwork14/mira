import React from "react";
import { CircleCheck, CirclePause, OctagonX, CircleHelp, TriangleAlert, Ban, Info, CircleSlash } from "lucide-react";
import type { StateInfo, IconName } from "../state";
import { useV3 } from "../context";
import { t3 } from "../i18n";

const ICONS: Record<IconName, React.ComponentType<any>> = { CircleCheck, CirclePause, OctagonX, CircleHelp, TriangleAlert, Ban, Info, CircleSlash };

export function StateIcon({ name, size = 14 }: { name: IconName; size?: number }) {
  const I = ICONS[name]; return <I width={size} height={size} aria-hidden="true" focusable="false" />;
}

/** v3 status badge (spec §0.3). Shape + icon + word; colour is secondary. Shape rules live in base.css via [data-state]. */
export function StatusBadge({ info, label, iconOnly = false, size }: { info: StateInfo; label?: string; iconOnly?: boolean; size?: number }) {
  const { locale } = useV3();
  const text = label ?? t3(locale, info.labelKey);
  return (
    <span className="v3-badge" data-state={info.state} data-icon-only={iconOnly ? "true" : undefined} title={iconOnly ? text : undefined} aria-label={iconOnly ? text : undefined} role={iconOnly ? "img" : undefined}>
      <StateIcon name={info.icon} size={size} />
      {!iconOnly && <span className="v3-badge__label">{text}</span>}
    </span>
  );
}
