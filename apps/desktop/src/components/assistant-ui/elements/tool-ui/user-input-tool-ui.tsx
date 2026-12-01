"use client";

import { useEffect, useId, useRef, useState } from "react";
import {
  ArrowRightIcon,
  CheckIcon,
  LoaderCircleIcon,
  MessageCircleQuestionIcon,
  PencilLineIcon,
  XIcon,
} from "lucide-react";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import Ajv2020 from "ajv/dist/2020";
import { Button } from "@/components/ui/button";
import type { PresentationContract } from "@/features/chat/generated/presentation-contract";
import schema from "@/features/chat/generated/presentation-contract.schema.json";
import { ToolCallFrame } from "./tool-call-frame";

export type UserInputPrompt = PresentationContract["userInputPrompt"];
export type UserInputResponse = PresentationContract["userInputResponse"];
export type UserInputResult = UserInputResponse["result"];
export type UserInputHistory = PresentationContract["userInputHistory"];

const ajv = new Ajv2020({ strict: true });
ajv.addFormat("uuid", /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i);
ajv.addKeyword("discriminator");

const argsValidator = ajv.compile<PresentationContract["userInputArgs"]>({
  $defs: schema.$defs,
  $ref: "#/$defs/UserInputArgs",
});
const promptValidator = ajv.compile<UserInputPrompt>({
  $defs: schema.$defs,
  $ref: "#/$defs/UserInputPromptV1",
});
const historyValidator = ajv.compile<UserInputHistory>({
  $defs: schema.$defs,
  $ref: "#/$defs/UserInputHistoryV1",
});

export function readUserInputPrompt(value: unknown) {
  return promptValidator(value) ? value : undefined;
}

export function readUserInputHistory(value: unknown) {
  return historyValidator(value) ? value : undefined;
}

export function UserInputAnswerHistory({
  history,
}: {
  history: UserInputHistory;
}) {
  return history.status === "skipped" ? (
    <p>已跳过提问</p>
  ) : (
    <div className="space-y-2">
      {history.answers.map((answer, index) => (
        <div key={index} className="space-y-1 whitespace-pre-wrap break-words">
          <blockquote className="border-s-2 border-border ps-2 text-muted-foreground">
            {answer.question}
          </blockquote>
          <p>{answer.answer}</p>
        </div>
      ))}
    </div>
  );
}

export const UserInputToolUI: ToolCallMessagePartComponent = (part) => {
  const asynchronous = part.toolName === "request_user_input_async";
  const finished = part.status.type === "complete" && !part.isError;
  const history =
    !asynchronous && finished ? readUserInputHistory(part.artifact) : undefined;
  const questions = argsValidator(part.args) ? part.args.questions : [];
  const resultLabel = !finished
    ? undefined
    : asynchronous
      ? "问题已发布"
      : history?.status === "answered"
        ? "已回答"
        : history?.status === "skipped"
          ? "已跳过"
          : "提问已结束";
  return (
    <ToolCallFrame part={part} resultLabel={resultLabel} readOnlyDetails>
      <section
        aria-label="提问详情"
        className="space-y-3 rounded-xl border border-border bg-muted/40 px-3 py-2.5 text-body"
      >
        {questions.length ? (
          <ol className="space-y-2 wrap-break-word">
            {questions.map(({ title, options }, index) => (
              <li key={index}>
                <p className="font-medium">{title}</p>
                {options?.length ? (
                  <ul className="mt-1 list-disc space-y-0.5 ps-5 text-muted-foreground">
                    {options.map((option, i) => (
                      <li key={i}>{option}</li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-muted-foreground">
            {part.status.type === "running"
              ? "正在准备问题"
              : "没有可展示的问题详情"}
          </p>
        )}
        {history && (
          <div className="border-t border-border pt-2.5" aria-label="答题结果">
            <UserInputAnswerHistory history={history} />
          </div>
        )}
      </section>
    </ToolCallFrame>
  );
};

type Answer = Extract<UserInputResult, { kind: "answered" }>["answers"][number];
export type UserInputDraft = Record<string, Answer>;

export function UserInputAnswerBubble({
  history,
}: {
  history: UserInputHistory;
}) {
  return (
    <div
      className="ms-auto w-fit max-w-[85%] rounded-[var(--ds-radius-xlarge)] bg-muted px-4 py-2.5 text-sm leading-relaxed"
      data-slot="user-input-history"
    >
      <UserInputAnswerHistory history={history} />
    </div>
  );
}

export function UserInputCard({
  prompt,
  enabled,
  busy,
  error,
  initialAnswers,
  onDraft,
  onSubmit,
}: {
  prompt: UserInputPrompt;
  enabled: boolean;
  busy: boolean;
  error?: string | undefined;
  initialAnswers?: UserInputDraft | undefined;
  onDraft?: ((answers: UserInputDraft) => void) | undefined;
  onSubmit: (result: UserInputResult) => void;
}) {
  const prefix = useId();
  const container = useRef<HTMLElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const reopen = useRef<HTMLButtonElement>(null);
  const [hidden, setHidden] = useState(false);
  const [answers, setAnswers] = useState<UserInputDraft>(
    () => initialAnswers ?? {},
  );
  const unavailable = !enabled || busy;
  const completed = prompt.questions.every(({ questionId }) => {
    const answer = answers[questionId];
    return (
      answer?.kind === "option" ||
      (answer?.kind === "text" && answer.text.trim() !== "")
    );
  });

  function record(answer: Answer) {
    const next = { ...answers, [answer.questionId]: answer };
    setAnswers(next);
    onDraft?.(next);
  }

  function toggle(visible: boolean) {
    setHidden(!visible);
    requestAnimationFrame(() =>
      (visible ? container.current : reopen.current)?.focus({
        preventScroll: true,
      }),
    );
  }

  useEffect(() => {
    if (prompt.mode === "blocking") {
      container.current?.focus({ preventScroll: true });
    }
  }, [prompt.mode]);

  return (
    <div className="mx-auto mb-2 w-full max-w-(--composer-max-width)">
      {hidden && (
        <Button
          ref={reopen}
          type="button"
          variant="outline"
          size="sm"
          onClick={() => toggle(true)}
        >
          <MessageCircleQuestionIcon aria-hidden="true" />
          显示问题
        </Button>
      )}
      <section
        ref={container}
        hidden={hidden}
        tabIndex={-1}
        aria-labelledby={prefix}
        className="rounded-[var(--ds-radius-xlarge)] border border-border bg-background px-3 pt-2 pb-2.5"
        data-slot="user-input-card"
        onKeyDown={(event) => {
          if (event.nativeEvent.isComposing || event.keyCode === 229) {
            return;
          }
          if (event.key === "Escape") {
            event.stopPropagation();
            toggle(false);
            return;
          }
          if (
            unavailable ||
            event.altKey ||
            event.ctrlKey ||
            event.metaKey ||
            event.shiftKey
          ) {
            return;
          }
          if (event.target instanceof HTMLTextAreaElement) {
            if (event.key === "Enter") {
              event.preventDefault();
              form.current?.requestSubmit();
            }
            return;
          }
          const question =
            prompt.questions.length === 1 ? prompt.questions[0] : undefined;
          const option = /^[1-3]$/.test(event.key)
            ? question?.options[Number(event.key) - 1]
            : undefined;
          if (question && option) {
            event.preventDefault();
            record({
              kind: "option",
              questionId: question.questionId,
              optionId: option.optionId,
            });
          }
        }}
      >
        <div className="flex items-center justify-between gap-2 ps-1">
          <h2
            id={prefix}
            className="flex items-center gap-2 text-body-small font-medium text-muted-foreground"
          >
            <MessageCircleQuestionIcon
              aria-hidden="true"
              className="size-3.5"
            />
            问题
          </h2>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label="收起问题"
            onClick={() => toggle(false)}
          >
            <XIcon aria-hidden="true" className="size-3.5" />
          </Button>
        </div>
        <form
          ref={form}
          className="max-h-[min(58vh,26rem)] space-y-3 overflow-y-auto p-1"
          onSubmit={(event) => {
            event.preventDefault();
            if (!unavailable && completed) {
              onSubmit({
                kind: "answered",
                answers: prompt.questions.map(
                  ({ questionId }) => answers[questionId]!,
                ),
              });
            }
          }}
        >
          {prompt.questions.map((question, questionIndex) => {
            const selected = answers[question.questionId];
            const last = questionIndex === prompt.questions.length - 1;
            return (
              <fieldset
                key={question.questionId}
                disabled={unavailable}
                className="min-w-0 space-y-1.5"
              >
                <legend className="mb-1 max-w-full px-1 text-body font-medium wrap-break-word">
                  {question.title}
                </legend>
                <div className="space-y-0.5 empty:hidden">
                  {question.options.map((option, index) => {
                    const checked =
                      selected?.kind === "option" &&
                      selected.optionId === option.optionId;
                    return (
                      <label
                        key={option.optionId}
                        className="group/option relative flex min-h-8 cursor-pointer items-center gap-2 rounded-[var(--ds-radius-medium)] border border-transparent px-1.5 py-1 text-body text-foreground hover:bg-muted has-checked:border-[var(--ds-border-selected)] has-checked:bg-[var(--ds-background-selected)] has-focus-visible:outline-2 has-focus-visible:outline-[var(--ds-border-focused)] has-disabled:cursor-default"
                      >
                        <input
                          type="radio"
                          className="absolute inset-0 m-0 size-full cursor-pointer opacity-0"
                          name={prefix + question.questionId}
                          checked={checked}
                          onChange={() =>
                            record({
                              kind: "option",
                              questionId: question.questionId,
                              optionId: option.optionId,
                            })
                          }
                        />
                        <span
                          aria-hidden="true"
                          className="grid size-5 shrink-0 place-items-center rounded-[var(--ds-radius-small)] border border-border bg-background text-body-small leading-none text-muted-foreground"
                        >
                          {index + 1}
                        </span>
                        <span className="min-w-0 flex-1 wrap-break-word">
                          {option.label}
                        </span>
                        {checked ? (
                          <CheckIcon
                            aria-hidden="true"
                            className="size-3.5 text-[var(--ds-text-selected)]"
                          />
                        ) : (
                          <ArrowRightIcon
                            aria-hidden="true"
                            className="size-3.5 text-muted-foreground opacity-0 group-hover/option:opacity-100 group-has-focus-visible/option:opacity-100"
                          />
                        )}
                      </label>
                    );
                  })}
                </div>
                <div className="relative flex min-h-10 flex-wrap items-end gap-1 rounded-[var(--ds-radius-large)] border border-transparent px-1 py-0.5 after:pointer-events-none after:absolute after:inset-0 after:rounded-[inherit] focus-within:has-[textarea:focus]:after:ring-2 focus-within:has-[textarea:focus]:after:ring-[var(--ds-border-focused)]">
                  <label className="flex min-w-36 flex-1 items-start gap-2 px-1.5 py-1.5">
                    <PencilLineIcon
                      aria-hidden="true"
                      className="mt-0.5 size-3.5 shrink-0 text-muted-foreground"
                    />
                    <textarea
                      aria-label={`自由回答：${question.title}`}
                      placeholder={
                        question.options.length ? "或自行撰写回复" : "填写回答"
                      }
                      rows={1}
                      maxLength={4096}
                      value={selected?.kind === "text" ? selected.text : ""}
                      className="field-sizing-content max-h-28 min-h-5 min-w-0 flex-1 resize-none bg-transparent text-body outline-none placeholder:text-muted-foreground"
                      onChange={(event) =>
                        record({
                          kind: "text",
                          questionId: question.questionId,
                          text: event.target.value,
                        })
                      }
                    />
                  </label>
                  {last && (
                    <div className="ms-auto flex shrink-0 items-center gap-1.5 self-end pb-0.5">
                      <Button
                        variant="outline"
                        size="sm"
                        className="rounded-full"
                        type="button"
                        onClick={() => onSubmit({ kind: "skipped" })}
                      >
                        跳过
                      </Button>
                      <Button
                        size="sm"
                        className="min-w-12 rounded-full"
                        type="submit"
                        aria-label="发送回答"
                        aria-busy={busy}
                        disabled={!completed || unavailable}
                      >
                        {busy ? (
                          <LoaderCircleIcon
                            className="size-4 motion-safe:animate-spin"
                            aria-hidden="true"
                          />
                        ) : (
                          "发送"
                        )}
                      </Button>
                    </div>
                  )}
                </div>
              </fieldset>
            );
          })}
          {error && (
            <p role="alert" className="px-1 text-body-small text-destructive">
              {error}
            </p>
          )}
        </form>
      </section>
    </div>
  );
}
