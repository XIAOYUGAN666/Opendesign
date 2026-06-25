import { AssistantShell } from "./assistant/AssistantShell";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerToolBar } from "./tools/ComposerToolBar";
import { CapabilityManagerProvider } from "./capabilities/CapabilityManagerProvider";
import {
  AppNavigationProvider,
} from "./navigation/AppNavigation";

export function App() {
  return (
    <RuntimeProvider>
      <CapabilityManagerProvider>
        <AppNavigationProvider>
          <DesktopApp />
        </AppNavigationProvider>
      </CapabilityManagerProvider>
    </RuntimeProvider>
  );
}

function DesktopApp() {
  return <AssistantShell composerToolbar={<ComposerToolBar />} />;
}
