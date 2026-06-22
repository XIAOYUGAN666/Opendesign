import { AssistantShell } from "./assistant/AssistantShell";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerToolBar } from "./tools/ComposerToolBar";
import { ToolRegistryProvider } from "./tools/ToolRegistryProvider";
import {
  AppNavigationProvider,
} from "./navigation/AppNavigation";

export function App() {
  return (
    <RuntimeProvider>
      <ToolRegistryProvider>
        <AppNavigationProvider>
          <DesktopApp />
        </AppNavigationProvider>
      </ToolRegistryProvider>
    </RuntimeProvider>
  );
}

function DesktopApp() {
  return <AssistantShell composerToolbar={<ComposerToolBar />} />;
}
