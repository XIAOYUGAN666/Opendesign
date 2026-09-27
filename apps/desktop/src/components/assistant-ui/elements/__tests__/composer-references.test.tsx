import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const fixturePath = path.resolve(
  process.cwd(),
  "../backend/agent-server/tests/fixtures/composer-directives.json",
);
const items = [
  { type: "skill", id: "review", label: "方案审查" },
  { type: "plugin", id: "rhino", label: "Rhino" },
  { type: "plugin", id: "dlubal-rfem", label: "Dlubal RFEM" },
  { type: "skill", id: "review", label: "review" },
];

test("official directives round trip and match the backend fixture", () => {
  // Execute the ESM-only official formatter in Node, without a Jest mock or copy.
  const cases = JSON.parse(execFileSync(process.execPath, ["--input-type=module", "-e", `
    import { unstable_defaultDirectiveFormatter as formatter } from '@assistant-ui/react';
    const cases = ${JSON.stringify(items)}.map(item => {
      const serialized = formatter.serialize(item);
      return { item, serialized, parsed: formatter.parse(serialized) };
    });
    process.stdout.write(JSON.stringify(cases));
  `], { encoding: "utf8" }));
  for (const entry of cases) {
    expect(entry.parsed).toEqual([{ kind: "mention", ...entry.item }]);
  }
  const fixture = {
    packages: { react: "0.15.22", lexical: "0.2.15" },
    cases,
  };
  if (process.env.UPDATE_COMPOSER_DIRECTIVES === "1") {
    writeFileSync(fixturePath, `${JSON.stringify(fixture, null, 2)}\n`);
  }
  expect(JSON.parse(readFileSync(fixturePath, "utf8"))).toEqual(fixture);
});
