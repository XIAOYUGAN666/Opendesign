import {
  createHashRouter,
  Navigate,
  RouterProvider,
  type RouteObject,
} from "react-router-dom";

import { AppShell } from "@/app/shell/app-shell";
import { WorkbenchRoute } from "@/app/routes/workbench/workbench-route";

import { APP_ROUTES } from "./routes";

// Route factories are intentionally exported beside the production Router so
// tests exercise the exact application route declaration with a memory Router.
// eslint-disable-next-line react-refresh/only-export-components
export function createAppRoutes() {
  return [
    {
      element: <AppShell />,
      children: [
        {
          index: true,
          element: <Navigate replace to={APP_ROUTES.workbench.path} />,
        },
        {
          path: APP_ROUTES.workbench.path,
          element: <WorkbenchRoute />,
        },
      ],
    },
  ] satisfies RouteObject[];
}

const router = createHashRouter(createAppRoutes());

export function AppRouter() {
  return <RouterProvider router={router} />;
}
