export type AppConfig = {
  readonly langGraphApiUrl: string;
  readonly langGraphAssistantId: string;
};

export class AppConfigError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "AppConfigError";
  }
}

function readRequiredString(
  env: Record<string, string | undefined>,
  key: "VITE_LANGGRAPH_API_URL" | "VITE_LANGGRAPH_ASSISTANT_ID",
) {
  const value = env[key]?.trim();

  if (!value) {
    throw new AppConfigError(`${key} is required.`);
  }

  return value;
}

function readHttpUrl(value: string) {
  let url: URL;

  try {
    url = new URL(value);
  } catch {
    throw new AppConfigError("VITE_LANGGRAPH_API_URL must be a valid URL.");
  }

  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new AppConfigError("VITE_LANGGRAPH_API_URL must use http or https.");
  }

  return url.toString().replace(/\/$/, "");
}

export function readAppConfig(
  env: Record<string, string | undefined>,
): AppConfig {
  const langGraphApiUrl = readHttpUrl(
    readRequiredString(env, "VITE_LANGGRAPH_API_URL"),
  );
  const langGraphAssistantId = readRequiredString(
    env,
    "VITE_LANGGRAPH_ASSISTANT_ID",
  );

  return { langGraphApiUrl, langGraphAssistantId };
}
