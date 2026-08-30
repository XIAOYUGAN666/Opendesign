import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "@fontsource-variable/jetbrains-mono/index.css";
import "@fontsource-variable/noto-sans-sc/index.css";
import "katex/dist/katex.min.css";
import { App } from "@/app/app";
import { createAgentServerControlPlane } from "@/app/bootstrap/control-plane-selection";
import "@/index.css";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Unable to find the application root element.");
}
const root = rootElement;

async function bootstrap() {
  const controlPlane = await createAgentServerControlPlane(
    import.meta.env.MODE,
    () => import.meta.env.VITE_E2E_AGENT_SERVER_URL,
  );

  createRoot(root).render(
    <StrictMode>
      <App controlPlane={controlPlane} />
    </StrictMode>,
  );
}

void bootstrap();
