import { Button } from "@/components/ui/button";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainRespond,
  useLangChainRespondAll,
} from "@assistant-ui/react-langchain";
import { agentRuntimeContextFromRunConfig } from "@/assistant/modelCatalog";
import {
  type LangGraphInterrupt,
  useResolvedLangGraphInterrupts,
} from "./useResolvedLangGraphInterrupts";
import { useLangGraphResumeRunConfig } from "./LangGraphRunConfigProvider";

type HitlDecisionType = "approve" | "reject";

type NormalizedHitlInterrupt = LangGraphInterrupt & {
  actionCount: number;
  allowedDecisionSets: HitlDecisionType[][];
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function normalizePayload(value: unknown): Record<string, unknown> | undefined {
  if (!isRecord(value)) return undefined;
  return isRecord(value.payload) ? value.payload : value;
}

function arrayProperty(
  record: Record<string, unknown>,
  snakeName: string,
  camelName: string,
): unknown[] {
  const value = record[snakeName] ?? record[camelName];
  return Array.isArray(value) ? value : [];
}

function normalizeHitlInterrupt(
  interrupt: LangGraphInterrupt,
): NormalizedHitlInterrupt | undefined {
  const payload = normalizePayload(interrupt.value);
  if (!payload) return undefined;

  const actionRequests = arrayProperty(
    payload,
    "action_requests",
    "actionRequests",
  ).filter(isRecord);
  const reviewConfigs = arrayProperty(
    payload,
    "review_configs",
    "reviewConfigs",
  ).filter(isRecord);

  if (actionRequests.length === 0 || reviewConfigs.length === 0) {
    return undefined;
  }

  const allowedDecisionSets = reviewConfigs.map((config) =>
    arrayProperty(config, "allowed_decisions", "allowedDecisions").filter(
      (decision): decision is HitlDecisionType =>
        decision === "approve" || decision === "reject",
    ),
  );

  return {
    ...interrupt,
    actionCount: actionRequests.length,
    allowedDecisionSets,
  };
}

function canApplyDecision(
  interrupt: NormalizedHitlInterrupt,
  decision: HitlDecisionType,
): boolean {
  if (interrupt.allowedDecisionSets.length === 0) return false;
  return interrupt.allowedDecisionSets.every((decisions) =>
    decisions.includes(decision),
  );
}

function hitlResponse(
  interrupt: NormalizedHitlInterrupt,
  decision: HitlDecisionType,
) {
  return {
    decisions: Array.from({ length: interrupt.actionCount }, () => ({
      type: decision,
    })),
  };
}

function resumeOptions(runConfig: unknown, interrupt?: LangGraphInterrupt) {
  const configurable = agentRuntimeContextFromRunConfig(runConfig);
  const options: Record<string, unknown> = {};

  if (Object.keys(configurable).length > 0) {
    options.config = { configurable };
  }
  if (interrupt?.id) {
    options.interruptId = interrupt.id;
  }
  if (Array.isArray(interrupt?.namespace)) {
    options.namespace = interrupt.namespace;
  }

  return options;
}

export function LangChainInterruptPanel() {
  const currentRunConfig = useAuiState((state) => state.composer.runConfig);
  const resumeRunConfig = useLangGraphResumeRunConfig(currentRunConfig);
  const pendingInterrupts = useResolvedLangGraphInterrupts();
  const respond = useLangChainRespond();
  const respondAll = useLangChainRespondAll();

  const hitlInterrupts = pendingInterrupts
    .map(normalizeHitlInterrupt)
    .filter(
      (value): value is NormalizedHitlInterrupt => value !== undefined,
    );

  if (hitlInterrupts.length === 0) return null;

  const canApprove = hitlInterrupts.every((item) =>
    canApplyDecision(item, "approve"),
  );
  const canReject = hitlInterrupts.every((item) =>
    canApplyDecision(item, "reject"),
  );

  const submitDecision = async (decision: HitlDecisionType) => {
    const configurable = agentRuntimeContextFromRunConfig(resumeRunConfig);
    if (!configurable.model) return;

    if (hitlInterrupts.length === 1) {
      const [single] = hitlInterrupts;
      await respond(
        hitlResponse(single, decision),
        resumeOptions(resumeRunConfig, single),
      );
      return;
    }

    const responses = Object.fromEntries(
      hitlInterrupts.flatMap((item) =>
        item.id ? [[item.id, hitlResponse(item, decision)]] : [],
      ),
    );
    if (Object.keys(responses).length !== hitlInterrupts.length) return;

    await respondAll(responses, resumeOptions(resumeRunConfig));
  };

  return (
    <section className="border-border bg-background rounded-md border p-3 text-sm">
      <div className="mb-2 font-medium">需要确认</div>
      <pre className="bg-muted max-h-48 overflow-auto rounded p-2 text-xs">
        {JSON.stringify(
          hitlInterrupts.map((item) => item.value),
          null,
          2,
        )}
      </pre>
      <div className="mt-3 flex justify-end gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={() => void submitDecision("reject")}
          disabled={!canReject}
        >
          拒绝
        </Button>
        <Button
          type="button"
          onClick={() => void submitDecision("approve")}
          disabled={!canApprove}
        >
          继续
        </Button>
      </div>
    </section>
  );
}
