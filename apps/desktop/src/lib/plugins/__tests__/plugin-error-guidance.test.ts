import {
  pluginLifecycleMessage,
  pluginOperationGuidance,
  pluginOperationMessage,
} from "@/lib/plugins/plugin-error-guidance";
import hostSchema from "@/lib/plugins/generated/host-contract.schema.json";

describe("plugin error guidance", () => {
  it("covers every category in the generated Host contract", () => {
    const categories = (
      hostSchema as { $defs: Record<string, { enum?: unknown }> }
    ).$defs.PluginError.enum;
    expect(Array.isArray(categories)).toBe(true);
    const covered = Object.keys(pluginOperationGuidance);
    expect([...covered].sort()).toEqual([...(categories as string[])].sort());
  });

  it("keeps the category out of the user-facing sentence and stays actionable", () => {
    const message = pluginOperationMessage("downloadFailed");
    expect(message.startsWith("操作未完成：")).toBe(true);
    expect(message).not.toContain("downloadFailed");
    expect(message).toContain("github.com");
  });

  it("falls back without leaking the raw category for an unknown value", () => {
    expect(pluginOperationMessage("somethingNew")).toBe(
      "操作未完成：请重试或查看插件诊断。",
    );
  });

  it("gives safe next steps for every Rhino public error category", () => {
    const categories = [
      "unsupportedRhinoVersion",
      "yakUnavailable",
      "nativePackageFailed",
      "bridgeRejected",
      "bridgeIncompatible",
      "providerStartFailed",
      "providerExited",
      "attachmentRejected",
      "toolCatalogMismatch",
      "resultUnknown",
    ];
    for (const category of categories) {
      expect(pluginOperationGuidance).toHaveProperty(category);
      expect(pluginOperationMessage(category)).not.toContain(category);
    }
    expect(pluginOperationMessage("resultUnknown")).toMatch(
      /可能(已|已经)执行/u,
    );
    expect(pluginOperationMessage("resultUnknown")).toMatch(/检查.*模型/u);
  });

  it("keeps activation and waiting states informational and repair explicit", () => {
    expect(pluginLifecycleMessage("activationPending")).toMatch(
      /手动.*重新打开 Rhino/u,
    );
    expect(pluginLifecycleMessage("waitingForRhino")).toMatch(/等待.*Rhino/u);
    expect(pluginLifecycleMessage("repairRequired")).toMatch(/重试/u);
    expect(pluginLifecycleMessage("repairRequired")).toMatch(
      /不会.*删除|保留.*配置/u,
    );
    expect(pluginLifecycleMessage("repairRequired")).toMatch(
      /不会.*启动 Rhino/u,
    );
  });
});
