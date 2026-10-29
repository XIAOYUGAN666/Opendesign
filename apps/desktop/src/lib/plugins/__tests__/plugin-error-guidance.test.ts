import {
  pluginLifecycleMessage,
  pluginConnectionMessage,
  pluginOperationGuidance,
  pluginOperationMessage,
} from "@/lib/plugins/plugin-error-guidance";
import hostSchema from "@/lib/plugins/generated/host-contract.v3.schema.json";

describe("plugin error guidance", () => {
  it("does not claim an installed package was discarded when native records mismatch", () => {
    const message = pluginOperationMessage("artifactMismatch");
    expect(message).toMatch(/原生组件/u);
    expect(message).not.toMatch(/已丢弃|已卸载/u);
  });
  it("reports a missing local software connection as an actionable connector state", () => {
    const message = pluginConnectionMessage(
      "disconnected",
      "softwareNotRunning",
    );
    expect(message).toContain("本机软件未启动");
    expect(message).toContain("重新连接");
    expect(message).not.toMatch(/认证失败|授权受限|额度受限/u);
  });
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

  it.each([
    "attachmentRejected",
    "resultUnknown",
    "missingSecret",
    "pluginBusy",
  ])(
    "keeps shared %s guidance independent of engineering software",
    (category) => {
      expect(pluginOperationMessage(category)).not.toMatch(
        /Rhino|Dlubal|RFEM/iu,
      );
    },
  );

  it("explains agent attachment failure without treating it as software disconnection", () => {
    const message = pluginOperationMessage("attachmentRejected");
    expect(message).toMatch(/接入智能体.*启用插件/u);
    expect(message).not.toMatch(/安全.*校验|诊断/u);
    expect(message).not.toMatch(/保持.*打开/u);
  });

  it("requires checking unknown engineering results before resubmission", () => {
    const message = pluginOperationMessage("resultUnknown");
    expect(message).toMatch(/可能(已|已经)执行/u);
    expect(message).toMatch(/检查.*模型.*文档/u);
    expect(message).toMatch(/确认状态前不要再次提交同一操作/u);
  });

  it("asks for required plugin credentials before continuing", () => {
    expect(pluginOperationMessage("missingSecret")).toMatch(/保存.*必需凭据/u);
  });

  it("waits for in-flight work without suggesting an unavailable force stop", () => {
    const message = pluginOperationMessage("pluginBusy");
    expect(message).toMatch(/在途操作/u);
    expect(message).toMatch(/稍后重试/u);
    expect(message).not.toMatch(/强制停止/u);
  });

  it("gives safe next steps for every Rhino public error category", () => {
    const categories = [
      "unsupportedRhinoVersion",
      "yakUnavailable",
      "nativePackageFailed",
      "bridgeRejected",
      "bridgeIncompatible",
      "connectorStartFailed",
      "connectorExited",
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
