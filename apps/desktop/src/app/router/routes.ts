export const APP_ROUTES = {
  workbench: {
    id: "workbench",
    path: "/workbench",
    label: "工作台",
  },
} as const;

export type AppRouteId = keyof typeof APP_ROUTES;
