import { readQueryRows } from "@/components/assistant-ui/elements/tool-ui/query-results-tool-ui";
it("renders only validated rows and never guesses a tree from formatted output", () => {
  expect(readQueryRows("1: model.py: possible hit")).toBeUndefined();
  expect(
    readQueryRows([{ path: "/workspace/a", line: 4, text: "match" }]),
  ).toEqual([{ path: "/workspace/a", line: 4, text: "match" }]);
  expect(
    readQueryRows([{ path: "/workspace/a", line: "guess", text: "match" }]),
  ).toBeUndefined();
});
