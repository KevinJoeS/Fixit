import type { ComponentType } from "react";
import { createBrowserRouter, isRouteErrorResponse, Navigate, Outlet, ScrollRestoration, useRouteError } from "react-router";
import { Button } from "@/components/ui/Button";
import { Loading, useTitle } from "@/components/ui/Page";
import { AppLayout } from "@/layouts/AppLayout";

/** Loads a page's code when it is first opened. */
const page = (load: () => Promise<{ default: ComponentType }>) => async () => ({ Component: (await load()).default });

/** Every page opens at its top. The browser's back button returns to the old position. */
function Root() {
  return (
    <>
      <Outlet />
      <ScrollRestoration />
    </>
  );
}

function RouteError() {
  const error = useRouteError();
  const missing = isRouteErrorResponse(error) && error.status === 404;
  useTitle(missing ? "Page not found" : "Page not loaded");
  return (
    <main className="mx-auto max-w-xl space-y-4 px-4 py-20">
      <h1 className="text-3xl font-bold">{missing ? "This page does not exist" : "This page did not load"}</h1>
      <p>
        {missing
          ? "The address may be wrong, or the page has moved."
          : "Something went wrong while showing this page. Reloading usually helps. Your saved data is not affected."}
      </p>
      <Button onClick={() => (missing ? window.location.assign("/app") : window.location.reload())}>
        {missing ? "Go to the overview" : "Reload"}
      </Button>
    </main>
  );
}

function FirstLoad() {
  return (
    <div className="mx-auto max-w-6xl px-4">
      <Loading>Opening FixIt</Loading>
    </div>
  );
}

export const router = createBrowserRouter([
  {
    Component: Root,
    ErrorBoundary: RouteError,
    HydrateFallback: FirstLoad,
    children: [
      { path: "/", element: <Navigate to="/about" replace /> },
      { path: "/about", lazy: page(() => import("@/pages/LandingPage")) },
      {
        path: "/app",
        Component: AppLayout,
        children: [
          {
            ErrorBoundary: RouteError,
            children: [
              { index: true, lazy: page(() => import("@/pages/DashboardPage")) },
              { path: "devices", lazy: page(() => import("@/pages/DevicesPage")) },
              { path: "devices/new", lazy: page(() => import("@/pages/DeviceFormPage")) },
              { path: "devices/:deviceId", lazy: page(() => import("@/pages/DevicePage")) },
              { path: "devices/:deviceId/edit", lazy: page(() => import("@/pages/DeviceFormPage")) },
              { path: "devices/:deviceId/diagnose", lazy: page(() => import("@/pages/StartCheckPage")) },
              { path: "sessions/:sessionId", lazy: page(() => import("@/pages/SessionPage")) },
              { path: "sessions/:sessionId/images", lazy: page(() => import("@/pages/SessionImagesPage")) },
              { path: "sessions/:sessionId/results", lazy: page(() => import("@/pages/ResultsPage")) },
              { path: "sessions/:sessionId/assessment", lazy: page(() => import("@/pages/AssessmentPage")) },
              { path: "reports", lazy: page(() => import("@/pages/ReportsPage")) },
              { path: "reports/:reportId", lazy: page(() => import("@/pages/ReportPage")) },
              { path: "settings", lazy: page(() => import("@/pages/SettingsPage")) },
            ],
          },
        ],
      },
    ],
  },
]);
