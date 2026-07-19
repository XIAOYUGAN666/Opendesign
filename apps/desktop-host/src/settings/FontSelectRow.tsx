import { ChevronDownIcon } from "lucide-react";
import { useId } from "react";

type FontOption<T extends string> = {
  value: T;
  label: string;
};

type FontSelectRowProps<T extends string> = {
  label: string;
  value: T;
  options: ReadonlyArray<FontOption<T>>;
  onValueChange: (value: T) => void;
};

export function FontSelectRow<T extends string>({
  label,
  value,
  options,
  onValueChange,
}: FontSelectRowProps<T>) {
  const id = useId();

  return (
    <div className="flex min-h-14 items-center justify-between gap-4 py-2">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <div className="relative w-52 shrink-0">
        <select
          id={id}
          value={value}
          onChange={(event) => onValueChange(event.target.value as T)}
          className="h-9 w-full appearance-none rounded-md border border-input bg-background px-3 pr-9 text-sm shadow-xs outline-none transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/40"
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDownIcon
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground"
        />
      </div>
    </div>
  );
}
