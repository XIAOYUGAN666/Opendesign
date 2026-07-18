import { AssistantShell } from "./assistant/AssistantShell";
import { AgentServerAutostart } from "./assistant/AgentServerAutostart";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerToolBar } from "./tools/ComposerToolBar";
import { McpServerManagerProvider } from "./mcp/McpServerManagerProvider";
import {
  AppNavigationProvider,
} from "./navigation/AppNavigation";
import { ThemeProvider } from "./theme/ThemeProvider";

export function App() {
  return (
    <ThemeProvider>
      <RuntimeProvider>
        <AgentServerAutostart />
        <McpServerManagerProvider>
          <AppNavigationProvider>
            <DesktopApp />
          </AppNavigationProvider>
        </McpServerManagerProvider>
      </RuntimeProvider>
    </ThemeProvider>
  );
}

function DesktopApp() {
  return <AssistantShell composerToolbar={<ComposerToolBar />} />;
}
