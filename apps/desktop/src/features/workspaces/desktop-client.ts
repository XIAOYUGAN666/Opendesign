import { invoke as tauriInvoke, isTauri } from "@tauri-apps/api/core";

export type WorkspaceDisplay = {
  readonly workspaceId: string;
  readonly workspaceBindingVersion: number;
  readonly displayPath: string;
};

export async function openWorkspaceFolder(
  workspaceId: string,
  workspaceBindingVersion: number,
): Promise<void> {
  if (
    !isTauri() ||
    !UUID_PATTERN.test(workspaceId) ||
    !Number.isSafeInteger(workspaceBindingVersion) ||
    workspaceBindingVersion < 1
  ) {
    throw new Error("Workspace folder unavailable");
  }
  const result: unknown = await tauriInvoke("open_workspace_folder", {
    workspaceId,
    workspaceBindingVersion,
  });
  if (result !== null && result !== undefined) {
    throw new Error("Unexpected response opening workspace folder");
  }
}

export async function getWorkspaceDisplay(
  workspaceId: string,
): Promise<WorkspaceDisplay> {
  if (!UUID_PATTERN.test(workspaceId))
    throw new WorkspacePickerError("contractViolation", false);
  if (!isTauri())
    throw new WorkspacePickerError("browserDevelopmentUnavailable", false);
  try {
    const value: unknown = await tauriInvoke("get_workspace_display", {
      workspaceId,
    });
    if (
      !isRecord(value) ||
      Object.keys(value).length !== 3 ||
      value.workspaceId !== workspaceId ||
      !Number.isSafeInteger(value.workspaceBindingVersion) ||
      (value.workspaceBindingVersion as number) <= 0 ||
      typeof value.displayPath !== "string" ||
      value.displayPath.length === 0 ||
      value.displayPath.length > 32767 ||
      /[\u0000-\u001f]/u.test(value.displayPath)
    ) {
      throw new WorkspacePickerError("contractViolation", false);
    }
    return value as WorkspaceDisplay;
  } catch (error) {
    if (error instanceof WorkspacePickerError) throw error;
    throw new WorkspacePickerError("requestFailed");
  }
}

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
  | "apiUnavailable"
  | "browserDevelopmentUnavailable"
  | "contractViolation"
  | "dialogFailure"
  | "intentRejected"
  | "requestFailed"
  | "requestTimeout";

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
    if (isRecord(error) && typeof error.retryable === "boolean") {
      switch (error.category) {
        case "apiUnavailable":
        case "contractViolation":
        case "dialogFailure":
        case "intentRejected":
        case "requestTimeout":
          throw new WorkspacePickerError(error.category, error.retryable);
      }
    }
    if (
      error instanceof Error &&
      error.message === "Invalid workspace folder selection"
    ) {
      throw new WorkspacePickerError("contractViolation", false);
    }
    throw new WorkspacePickerError("requestFailed");
  }
}
