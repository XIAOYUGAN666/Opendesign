import { createContext, useContext } from "react";

import type {
  AgentServerConnection,
  AgentServerPublicError,
} from "@/app/bootstrap/agent-server-control-plane";

export type DesktopBootstrapError = AgentServerPublicError;

export type DesktopBootstrapState =
  | { readonly phase: "booting" }
  | { readonly phase: "startingAgentServer" }
  | { readonly phase: "waitingForReadiness" }
  | { readonly phase: "ready"; readonly connection: AgentServerConnection }
  | { readonly phase: "failed"; readonly error: DesktopBootstrapError };

export type DesktopBootstrapContextValue = {
  readonly state: DesktopBootstrapState;
  readonly lastReadyConnection?: AgentServerConnection;
  readonly retry: () => Promise<void>;
};

export const DesktopBootstrapContext =
  createContext<DesktopBootstrapContextValue | null>(null);

export function useDesktopBootstrap() {
  const value = useContext(DesktopBootstrapContext);

  if (!value) {
    throw new Error(
      "useDesktopBootstrap must be used within DesktopBootstrapProvider.",
    );
  }

  return value;
}
