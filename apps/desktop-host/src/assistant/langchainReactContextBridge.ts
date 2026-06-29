import { useCallback, useMemo } from "react";
import * as real from "@langchain/react-real";

export * from "@langchain/react-real";

type SubmitOptions = unknown;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function withoutRuntimeContextBridge(
  config: Record<string, unknown> | undefined,
): Record<string, unknown> | undefined {
  if (!isRecord(config)) return config;

  const configurable = config.configurable;
  if (!isRecord(configurable) || !isRecord(configurable.context)) return config;

  const { context: _context, ...configurableRest } = configurable;
  const nextConfig = { ...config };
  if (Object.keys(configurableRest).length === 0) {
    delete nextConfig.configurable;
  } else {
    nextConfig.configurable = configurableRest;
  }

  return Object.keys(nextConfig).length === 0 ? undefined : nextConfig;
}

export function promoteRuntimeContextSubmitOptions(options: SubmitOptions): SubmitOptions {
  if (!isRecord(options)) return options;

  const config = isRecord(options.config) ? options.config : undefined;
  const configurable = isRecord(config?.configurable) ? config.configurable : undefined;
  const bridgedContext = isRecord(configurable?.context) ? configurable.context : undefined;
  const explicitContext = isRecord(options.context) ? options.context : undefined;
  const context = explicitContext ?? bridgedContext;
  if (!context) return options;

  const next: Record<string, unknown> = { ...options, context };
  const nextConfig = withoutRuntimeContextBridge(config);
  if (nextConfig) {
    next.config = nextConfig;
  } else {
    delete next.config;
  }
  return next;
}

export function useStream(...args: Parameters<typeof real.useStream>): ReturnType<typeof real.useStream> {
  const stream = real.useStream(...args);
  const submit = useCallback(
    (values: Parameters<typeof stream.submit>[0], options?: Parameters<typeof stream.submit>[1]) =>
      stream.submit(values, promoteRuntimeContextSubmitOptions(options) as Parameters<typeof stream.submit>[1]),
    [stream],
  );

  return useMemo(
    () =>
      new Proxy(stream, {
        get(target, property, receiver) {
          if (property === "submit") return submit;
          return Reflect.get(target, property, receiver);
        },
      }),
    [stream, submit],
  );
}
