import { render, screen } from "@testing-library/react";
import { SkillCard } from "@/components/plugins/skills/skill-card";
import { SkillFilePreview } from "@/components/plugins/skills/skill-file-preview";

jest.mock("react-markdown", () => ({
  __esModule: true,
  default: ({
    children,
    skipHtml,
    urlTransform,
    components,
  }: {
    children: string;
    skipHtml: boolean;
    urlTransform: (url: string) => string;
    components: {
      img: () => null;
      a: ({ children }: { children: string }) => React.ReactNode;
    };
  }) => (
    <div data-testid="markdown-safety">
      {skipHtml &&
      urlTransform("https://example.com/image.png") === "" &&
      urlTransform("javascript:alert(1)") === "" &&
      components.img() === null &&
      components.a({ children: "link" })
        ? children
        : "UNSAFE"}
    </div>
  ),
}));
jest.mock("remark-gfm", () => ({ __esModule: true, default: () => undefined }));

const entry = {
  id: "rfem-timber-engineering",
  name: "RFEM 木结构工程",
  description: "测试",
  source: "bundled" as const,
  digest: `sha256:${"a".repeat(64)}`,
  files: [],
  installState: "available" as const,
  trustState: "notRequired" as const,
  revision: 0,
};

test("the whole skill card opens detail and the marker is only install state", () => {
  const open = jest.fn();
  const view = render(<SkillCard entry={entry} onOpen={open} />);
  const button = screen.getByRole("button", {
    name: "查看技能 RFEM 木结构工程",
  });
  expect(button).toContainElement(screen.getByLabelText("未安装"));
  button.click();
  expect(open).toHaveBeenCalledTimes(1);
  view.rerender(
    <SkillCard entry={{ ...entry, installState: "installed" }} onOpen={open} />,
  );
  expect(button).toContainElement(screen.getByLabelText("已安装"));
});

test("skill Markdown passes restrictive rendering options", () => {
  render(
    <SkillFilePreview
      preview={{
        kind: "markdown",
        sizeBytes: 90,
        text: '# Safe\n<img src="https://example.com/x" />\n![remote](https://example.com/image.png)\n[click](javascript:alert(1))',
      }}
    />,
  );
  expect(screen.getByTestId("markdown-safety")).not.toHaveTextContent("UNSAFE");
});
