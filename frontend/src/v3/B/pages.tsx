import React from "react";
import type { EventPageProps, InboxPageProps, PageProps } from "../types";
/** PLACEHOLDER pages for direction B. */
const P = ({ name }: { name: string }) => <div style={{ padding: 24 }}>Direction B · {name} (not implemented yet)</div>;
export const OverviewB = (_: PageProps) => <P name="Overview" />;
export const ActivityB = (_: EventPageProps) => <P name="Activity" />;
export const InvestigationB = (_: EventPageProps) => <P name="Investigation" />;
export const InboxB = (_: InboxPageProps) => <P name="Security Inbox" />;
export const AiConnectionsB = (_: PageProps) => <P name="AI Connections" />;
