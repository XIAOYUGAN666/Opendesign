import { pluginOperationGuidance, pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
import hostSchema from "@/lib/plugins/generated/host-contract.schema.json";

describe("plugin error guidance", () => {
  it("covers every category in the generated Host contract", () => {
    const categories = (hostSchema as { $defs: Record<string, { enum?: unknown }> }).$defs
      .PluginError.enum;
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
});
