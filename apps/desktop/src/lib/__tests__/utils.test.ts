import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cn } from "@/lib/utils";

const css = readFileSync(resolve(process.cwd(), "src/app/globals.css"), "utf8");
const typographyRoles = [
  ...css.matchAll(/@utility (text-(?:body|heading|metric|code)[\w-]*)\s*\{/gu),
].map((match) => match[1]);

test("typography roles compose with text colors in either order", () => {
  expect(typographyRoles.length).toBeGreaterThan(0);
  for (const role of typographyRoles) {
    expect(cn(role, "text-foreground")).toBe(`${role} text-foreground`);
    expect(cn("text-foreground", role)).toBe(`text-foreground ${role}`);
    expect(cn(role, "text-(--ds-text-subtle)")).toBe(
      `${role} text-(--ds-text-subtle)`,
    );
    expect(cn("text-(--ds-text-subtle)", role)).toBe(
      `text-(--ds-text-subtle) ${role}`,
    );
  }
});

test("typography roles merge as font sizes and retain explicit weight", () => {
  expect(cn("text-body", "text-heading-small")).toBe("text-heading-small");
  expect(cn("text-body-small", "text-body", "font-semibold")).toBe(
    "text-body font-semibold",
  );
  expect(cn("text-red-500", "text-blue-500")).toBe("text-blue-500");
  expect(cn("text-sm", "text-body-small")).toBe("text-body-small");
  expect(cn("text-body-small", "text-lg")).toBe("text-lg");
});
