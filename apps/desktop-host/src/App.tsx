import { AssistantShell } from "./assistant/AssistantShell";
import { AgentServerAutostart } from "./assistant/AgentServerAutostart";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerToolBar } from "./tools/ComposerToolBar";
import { McpServerManagerProvider } from "./mcp/McpServerManagerProvider";
import {
  AppNavigationProvider,
} from "./navigation/AppNavigation";
import { FontProvider } from "./fonts/FontProvider";
import { ThemeProvider } from "./theme/ThemeProvider";

export function App() {
  return (
    <ThemeProvider>
      <FontProvider>
        <AppNavigationProvider>
          <RuntimeProvider>
            <AgentServerAutostart />
            <McpServerManagerProvider>
              <DesktopApp />
            </McpServerManagerProvider>
          </RuntimeProvider>
        </AppNavigationProvider>
      </FontProvider>
    </ThemeProvider>
  );
}

function DesktopApp() {
  return <AssistantShell composerToolbar={<ComposerToolBar />} />;
}
