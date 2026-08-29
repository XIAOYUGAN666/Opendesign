import { AppProviders } from "@/app/providers/app-providers";
import { AppRouter } from "@/app/router/app-router";
import { AppConfigError, type AppConfig, readAppConfig } from "@/config/env";

export function App() {
  let config: AppConfig | undefined;
  let configError: string | undefined;

  try {
    config = readAppConfig(import.meta.env);
  } catch (error) {
    configError =
      error instanceof AppConfigError ? error.message : "应用配置无效。";
  }

  if (!config) {
    return (
      <main
        aria-label="OpenDesign AI 桌面端"
        className="grid h-dvh place-items-center bg-background p-6 text-foreground"
      >
        <p role="alert" className="max-w-md text-sm text-destructive">
          {configError ?? "应用配置无效。"}
          请在应用启动前设置相应的 VITE_ 配置项。
        </p>
      </main>
    );
  }

  return (
    <AppProviders config={config}>
      <AppRouter />
    </AppProviders>
  );
}
