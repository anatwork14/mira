import type { Direction } from "../types";
import Shell from "./Shell";
import { OverviewA, ActivityA, InvestigationA, InboxA, AiConnectionsA } from "./pages";
const direction: Direction = { Shell, Overview: OverviewA, Activity: ActivityA, Investigation: InvestigationA, Inbox: InboxA, AiConnections: AiConnectionsA };
export default direction;
