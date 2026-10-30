import { readWebResults } from "@/components/assistant-ui/elements/tool-ui/web-search-tool-ui";
it("keeps only actual safe links and never guesses links from prose", () => {
  expect(readWebResults("See https://example.org")).toBeUndefined();
  expect(
    readWebResults({
      results: [{ title: "Guide", url: "javascript:alert(1)" }],
    }),
  ).toBeUndefined();
  expect(
    readWebResults({
      results: [
        {
          title: "Guide",
          url: "https://example.org/guide",
          snippet: "Actual excerpt",
        },
      ],
    }),
  ).toEqual([
    {
      title: "Guide",
      url: "https://example.org/guide",
      domain: "example.org",
      snippet: "Actual excerpt",
    },
  ]);
});
