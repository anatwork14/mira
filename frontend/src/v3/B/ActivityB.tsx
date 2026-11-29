import React from "react";
import type { EventPageProps } from "../types";
import InvestigationB from "./InvestigationB";

/** Activity route in Graphite = the same three-pane investigation (list pane = activity stream). */
export default function ActivityB(p: EventPageProps) { return <InvestigationB {...p} page="activity" />; }
