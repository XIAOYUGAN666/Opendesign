import { invoke as tauriInvoke, isTauri } from "@tauri-apps/api/core";

export type WorkspaceFolderIntentSummary = {
  readonly id: string;
  readonly displayName: string;
  readonly displayPath: string;
  readonly expiresAt: string;
};

export type WorkspaceFolderSelection =
  | { readonly outcome: "cancelled" }
  | {
      readonly outcome: "selected";
      readonly intent: WorkspaceFolderIntentSummary;
    };

export type WorkspacePickerErrorCategory =
  "browserDevelopmentUnavailable" | "requestFailed" | "contractViolation";

export class WorkspacePickerError extends Error {
  readonly category: WorkspacePickerErrorCategory;
  readonly retryable: boolean;

  constructor(
    category: WorkspacePickerErrorCategory,
    retryable = category === "requestFailed",
  ) {
    super("Workspace folder selection failed");
    this.name = "WorkspacePickerError";
    this.category = category;
    this.retryable = retryable;
  }
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isTimestamp(value: unknown): value is string {
  return typeof value === "string" && !Number.isNaN(Date.parse(value));
}

export function parseWorkspaceFolderSelection(
  value: unknown,
): WorkspaceFolderSelection {
  if (!isRecord(value) || typeof value.outcome !== "string") {
    throw new Error("Invalid workspace folder selection");
  }
  if (value.outcome === "cancelled" && Object.keys(value).length === 1) {
    return { outcome: "cancelled" };
  }
  if (
    value.outcome !== "selected" ||
    Object.keys(value).length !== 2 ||
    !isRecord(value.intent) ||
    Object.keys(value.intent).length !== 4 ||
    typeof value.intent.id !== "string" ||
    !UUID_PATTERN.test(value.intent.id) ||
    typeof value.intent.displayName !== "string" ||
    value.intent.displayName.length === 0 ||
    typeof value.intent.displayPath !== "string" ||
    !/^…\/[^/\\]+$/u.test(value.intent.displayPath) ||
    !isTimestamp(value.intent.expiresAt)
  ) {
    throw new Error("Invalid workspace folder selection");
  }

  return {
    outcome: "selected",
    intent: {
      id: value.intent.id,
      displayName: value.intent.displayName,
      displayPath: value.intent.displayPath,
      expiresAt: value.intent.expiresAt,
    },
  };
}

export type PickWorkspaceFolderOptions = {
  readonly isTauriRuntime?: () => boolean;
  readonly invokeImpl?: (command: string) => Promise<unknown>;
  readonly browserFixture?: () => Promise<unknown>;
};

export async function pickWorkspaceFolder(
  options: PickWorkspaceFolderOptions = {},
): Promise<WorkspaceFolderSelection> {
  const isTauriRuntime = options.isTauriRuntime ?? isTauri;
  try {
    let payload: unknown;
    if (isTauriRuntime()) {
      payload = await (options.invokeImpl ?? tauriInvoke)(
        "pick_workspace_folder",
      );
    } else if (options.browserFixture) {
      payload = await options.browserFixture();
    } else {
      throw new WorkspacePickerError("browserDevelopmentUnavailable", false);
    }
    return parseWorkspaceFolderSelection(payload);
  } catch (error) {
    if (error instanceof WorkspacePickerError) throw error;
    if (
      error instanceof Error &&
      error.message === "Invalid workspace folder selection"
    ) {
      throw new WorkspacePickerError("contractViolation", false);
    }
    throw new WorkspacePickerError("requestFailed");
  }
}
