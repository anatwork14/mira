import React from "react";
import type { EventPageProps, InboxPageProps, PageProps } from "../types";
/** PLACEHOLDER pages for direction C. */
const P = ({ name }: { name: string }) => <div style={{ padding: 24 }}>Direction C · {name} (not implemented yet)</div>;
export const OverviewC = (_: PageProps) => <P name="Overview" />;
export const ActivityC = (_: EventPageProps) => <P name="Activity" />;
export const InvestigationC = (_: EventPageProps) => <P name="Investigation" />;
export const InboxC = (_: InboxPageProps) => <P name="Security Inbox" />;
export const AiConnectionsC = (_: PageProps) => <P name="AI Connections" />;
