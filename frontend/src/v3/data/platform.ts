// WP3-owned (after K0): hooks/fetches for AI Connections, Policies, Knowledge, Runtime, Diagnostics, Settings, Onboarding.
// Rules: the ONLY place WP3 may call the network is through `apiRequest` (src/api.ts). Shared hooks in ../data.ts are read-only for WP3.
export { apiRequest } from "../../api";
