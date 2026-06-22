import { AssistantShell } from "./assistant/AssistantShell";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerMcpToolbar } from "./mcp/ComposerMcpToolbar";
import { ToolRegistryProvider } from "./mcp/ToolRegistryProvider";
import {
  AppNavigationProvider,
  useAppNavigation,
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
  const navigation = useAppNavigation();
  return (
    <AssistantShell
      composerToolbar={
        <ComposerMcpToolbar onOpenDetails={navigation.openPlugin} />
      }
    />
  );
}
