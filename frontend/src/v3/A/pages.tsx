import React from "react";
import type { EventPageProps, InboxPageProps, PageProps } from "../types";
/** PLACEHOLDER pages for direction A. */
const P = ({ name }: { name: string }) => <div style={{ padding: 24 }}>Direction A · {name} (not implemented yet)</div>;
export const OverviewA = (_: PageProps) => <P name="Overview" />;
export const ActivityA = (_: EventPageProps) => <P name="Activity" />;
export const InvestigationA = (_: EventPageProps) => <P name="Investigation" />;
export const InboxA = (_: InboxPageProps) => <P name="Security Inbox" />;
export const AiConnectionsA = (_: PageProps) => <P name="AI Connections" />;
