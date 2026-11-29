import React, { Suspense, lazy } from "react";
import type { PageId, Route } from "./types";
import { Loading } from "./components/Feedback";

const ActivityPage = lazy(() => import("../pages/ActivityPage"));
const TrustSoftwarePage = lazy(() => import("../pages/TrustSoftwarePage"));
const KnowledgeGraphPage = lazy(() => import("../pages/KnowledgeGraphPage"));
const LabInboxPage = lazy(() => import("../pages/LabInboxPage"));
const PlatformControlPage = lazy(() => import("../pages/PlatformControlPage"));
const AppearanceStudioPage = lazy(() => import("../pages/AppearanceStudioPage"));
const DevOpsLogsPage = lazy(() => import("../pages/DevOpsLogsPage"));
const TemporalTracePage = lazy(() => import("../pages/TemporalTracePage"));

/** Pages that are NOT redesigned in the prototypes render the existing implementation inside the new shell (spec §0.6). */
export function LegacyPage({ page, navigate }: { page: PageId; navigate: (r: Route) => void }) {
  return (
    <div className="v3-legacy">
      <Suspense fallback={<Loading rows={5} />}>
        {page === "activity" && <ActivityPage onOpenTrace={(id: string) => navigate({ page: "investigation", eventId: id })} />}
        {page === "web" && <TrustSoftwarePage />}
        {page === "knowledge" && <KnowledgeGraphPage />}
        {page === "policies" && <LabInboxPage />}
        {page === "runtime" && <><PlatformControlPage /><div style={{ height: 24 }} /><TemporalTracePage /></>}
        {page === "settings" && <AppearanceStudioPage />}
        {page === "diagnostics" && <DevOpsLogsPage />}
      </Suspense>
    </div>
  );
}
export const REDESIGNED: PageId[] = ["overview", "inbox", "investigation", "ai"];
