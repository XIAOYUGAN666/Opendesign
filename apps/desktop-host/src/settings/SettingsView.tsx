import { CheckIcon, MonitorIcon, MoonIcon, SunIcon } from "lucide-react";
import {
  CODE_FONT_OPTIONS,
  UI_FONT_OPTIONS,
} from "@/fonts/fontPreferences";
import { cn } from "@/lib/utils";
import { FontSelectRow } from "@/settings/FontSelectRow";
import { useTheme } from "@/theme/ThemeProvider";
import type { ThemeMode } from "@/theme/theme";
import { useFonts } from "@/fonts/FontProvider";

const themeOptions: Array<{
  mode: ThemeMode;
  label: string;
  description: string;
  icon: typeof MonitorIcon;
}> = [
  {
    mode: "system",
    label: "跟随系统",
    description: "随 Windows 外观自动切换",
    icon: MonitorIcon,
  },
  {
    mode: "light",
    label: "浅色",
    description: "始终使用浅色界面",
    icon: SunIcon,
  },
  {
    mode: "dark",
    label: "深色",
    description: "始终使用深色界面",
    icon: MoonIcon,
  },
];

export function SettingsView() {
  const { mode, setMode } = useTheme();
  const { uiFont, codeFont, setUiFont, setCodeFont } = useFonts();

  return (
    <section
      aria-labelledby="appearance-heading"
      className="mx-auto w-full max-w-[680px] p-6 sm:p-8"
    >
      <header className="pr-10">
        <h2
          id="appearance-heading"
          className="text-lg font-semibold tracking-tight"
        >
          外观
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          选择 OpenDesign 在这台设备上的显示方式。
        </p>
      </header>

      <div className="mt-8 rounded-xl border bg-card p-5 text-card-foreground">
        <div>
          <h3 className="text-sm font-medium">主题</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            更改会立即应用，并在下次启动时保留。
          </p>
        </div>

        <fieldset
          role="radiogroup"
          aria-label="主题"
          className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3"
        >
          <legend className="sr-only">主题</legend>
          {themeOptions.map((option) => {
            const selected = mode === option.mode;
            const Icon = option.icon;
            return (
              <label
                key={option.mode}
                className={cn(
                  "relative flex min-h-24 cursor-pointer flex-col rounded-lg border p-3 transition-colors",
                  "focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/40",
                  selected
                    ? "border-foreground/20 bg-accent text-accent-foreground"
                    : "border-border bg-background hover:bg-accent/60",
                )}
              >
                <input
                  className="sr-only"
                  type="radio"
                  name="theme"
                  value={option.mode}
                  checked={selected}
                  onChange={() => setMode(option.mode)}
                />
                <Icon className="size-4" aria-hidden="true" />
                <span className="mt-3 text-sm font-medium">{option.label}</span>
                <span className="mt-1 text-xs leading-4 text-muted-foreground">
                  {option.description}
                </span>
                {selected ? (
                  <CheckIcon
                    className="absolute right-3 top-3 size-4"
                    aria-hidden="true"
                  />
                ) : null}
              </label>
            );
          })}
        </fieldset>
      </div>

      <div className="mt-4 rounded-xl border bg-card p-5 text-card-foreground">
        <div>
          <h3 className="text-sm font-medium">字体</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            界面文字和代码文字可分别设置，更改会立即应用并保留。
          </p>
        </div>
        <div className="mt-3 divide-y divide-border">
          <FontSelectRow
            label="UI 字体"
            value={uiFont}
            options={UI_FONT_OPTIONS}
            onValueChange={setUiFont}
          />
          <FontSelectRow
            label="代码字体"
            value={codeFont}
            options={CODE_FONT_OPTIONS}
            onValueChange={setCodeFont}
          />
        </div>
      </div>
    </section>
  );
}
