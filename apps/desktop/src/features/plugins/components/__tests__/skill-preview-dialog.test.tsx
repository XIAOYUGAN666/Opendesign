import { render, screen } from "@testing-library/react";
import {
  SkillMarkdown,
  SkillPreviewDialog,
} from "@/features/plugins/components/skills/skill-preview-dialog";
it("renders_static_skill_content_without_execution_or_external_navigation", () => {
  render(
    <SkillMarkdown
      markdown={
        "---\nname: hidden-frontmatter\n---\n# Safe body\n[external](https://example.com)\n![image](https://example.com/image.png)\n<script>alert(1)</script>"
      }
    />,
  );
  expect(screen.getByRole("heading", { name: "Safe body" })).toBeVisible();
  expect(screen.queryByText("hidden-frontmatter")).not.toBeInTheDocument();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
  expect(document.querySelector("script")).toBeNull();
});
it("pending_content_uses_a_corresponding_skeleton", () => {
  render(
    <SkillPreviewDialog
      open
      onOpenChange={jest.fn()}
      title="示例技能"
      name="example"
    />,
  );
  expect(
    screen.getByRole("status", { name: "正在加载技能内容" }),
  ).toBeInTheDocument();
  expect(document.querySelector('[data-slot="skeleton"]')).not.toBeNull();
});
