// WP2-owned (after K0): hooks/fetches for Overview, Activity, Inbox, Investigation, Web & Software.
// Rules: the ONLY place WP2 may call the network is through `apiRequest` (src/api.ts). Shared hooks in ../data.ts are read-only for WP2.
export { apiRequest } from "../../api";
