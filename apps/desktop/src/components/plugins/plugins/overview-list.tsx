import { CircleArrowRight } from "lucide-react";

export function OverviewList({
  description,
}: {
  readonly description?: string | null;
}) {
  const items = (description ?? "")
    .split(/\r?\n/u)
    .map((line) => line.trim().replace(/^(?:[-*•]\s+|\d+[.)]\s+)/u, ""))
    .filter(Boolean);
  if (!items.length) return null;
  return (
    <ul className="flex flex-col gap-2 text-body text-muted-foreground">
      {items.map((item, index) => (
        <li key={`${index}:${item}`} className="flex items-start gap-2">
          <CircleArrowRight
            aria-hidden="true"
            className="mt-0.5 size-3.5 shrink-0"
          />
          <span className="min-w-0 break-words">{item}</span>
        </li>
      ))}
    </ul>
  );
}
