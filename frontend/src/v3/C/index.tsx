import type { Direction } from "../types";
import Shell from "./Shell";
import { OverviewC, ActivityC, InvestigationC, InboxC, AiConnectionsC } from "./pages";
const direction: Direction = { Shell, Overview: OverviewC, Activity: ActivityC, Investigation: InvestigationC, Inbox: InboxC, AiConnections: AiConnectionsC };
export default direction;
