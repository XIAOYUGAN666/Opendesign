"use client";

import { useEffect, useState, type ComponentProps } from "react";
import { cn } from "@/lib/utils";

const TICK_INTERVAL_MS = 120;

export interface ThreadItemLoaderProps extends ComponentProps<"div"> {
  readonly tick?: number;
}

export function ThreadItemLoader({
  tick: externalTick,
  className,
  ...props
}: ThreadItemLoaderProps) {
  const [internalTick, setInternalTick] = useState(0);

  useEffect(() => {
    if (externalTick !== undefined) return;
    const intervalId = window.setInterval(() => {
      setInternalTick((currentTick) => currentTick + 1);
    }, TICK_INTERVAL_MS);

    return () => window.clearInterval(intervalId);
  }, [externalTick]);

  const tick = externalTick ?? internalTick;
  const pixelOffset = Math.floor(tick / 3);

  return (
    <div
      data-slot="thread-item-loader"
      role="status"
      aria-label="正在生成"
      className={cn(
        "grid size-4 shrink-0 grid-cols-3 gap-0.5 items-center justify-center",
        className,
      )}
      {...props}
    >
      {Array.from({ length: 9 }, (_, index) => {
        const active = (index * 2 + pixelOffset) % 9 < 3;

        return (
          <span
            key={index}
            aria-hidden="true"
            className={cn(
              "size-1 rounded-[1px] bg-current transition-opacity duration-300 motion-reduce:transition-none",
              active ? "opacity-90" : "opacity-20",
            )}
          />
        );
      })}
    </div>
  );
}

export function formatThreadTime(
  dateInput?: Date | string | number | null,
  now: number = Date.now(),
): string {
  if (!dateInput) return "刚刚创建";
  const date = typeof dateInput === "object" ? dateInput : new Date(dateInput);
  if (isNaN(date.getTime())) return "刚刚创建";

  const diffMs = Math.max(0, now - date.getTime());
  const pad = (n: number) => n.toString().padStart(2, "0");
  const hours = pad(date.getHours());
  const minutes = pad(date.getMinutes());
  const timeStr = `${hours}:${minutes}`;

  const minuteMs = 60 * 1000;
  const hourMs = 60 * minuteMs;
  const dayMs = 24 * hourMs;

  let relative = "";
  if (diffMs < minuteMs) {
    relative = "刚刚";
  } else if (diffMs < hourMs) {
    const mins = Math.floor(diffMs / minuteMs);
    relative = `${mins}分钟前`;
  } else if (diffMs < dayMs) {
    const hoursCount = Math.floor(diffMs / hourMs);
    relative = `${hoursCount}小时前`;
  } else if (diffMs < 2 * dayMs) {
    relative = "昨天";
  } else if (diffMs < 7 * dayMs) {
    const daysCount = Math.floor(diffMs / dayMs);
    relative = `${daysCount}天前`;
  } else {
    relative = `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  }

  return `${relative} ${timeStr}`;
}
