import { AppProviders } from "@/app/providers/app-providers";
import { AppRouter } from "@/app/router/app-router";
import {
  type AgentServerControlPlane,
  createTauriAgentServerControlPlane,
} from "@/app/bootstrap/agent-server-control-plane";

const productionControlPlane = createTauriAgentServerControlPlane();

type AppProps = {
  readonly controlPlane?: AgentServerControlPlane;
};

export function App({ controlPlane = productionControlPlane }: AppProps) {
  return (
    <AppProviders controlPlane={controlPlane}>
      <AppRouter />
    </AppProviders>
  );
}
