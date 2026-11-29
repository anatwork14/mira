import type { Direction } from "../types";
import Shell from "./Shell";
import { OverviewB, ActivityB, InvestigationB, InboxB, AiConnectionsB } from "./pages";
const direction: Direction = { Shell, Overview: OverviewB, Activity: ActivityB, Investigation: InvestigationB, Inbox: InboxB, AiConnections: AiConnectionsB };
export default direction;
