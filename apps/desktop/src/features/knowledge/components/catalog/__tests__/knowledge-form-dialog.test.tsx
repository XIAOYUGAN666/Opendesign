import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { KnowledgeFormDialog } from "@/features/knowledge/components/catalog/knowledge-form-dialog";

beforeEach(() => sessionStorage.clear());

test("failed save retains the name and cancel never submits it", async () => {
  const submit = jest.fn().mockRejectedValue(new Error("unavailable"));
  render(<KnowledgeFormDialog onSubmit={submit} />);
  fireEvent.click(screen.getByRole("button", { name: "新建知识库" }));
  fireEvent.change(screen.getByRole("textbox", { name: "名称" }), {
    target: { value: "结构资料草稿" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  expect(await screen.findByText("保存失败，请重试")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "名称" })).toHaveValue(
    "结构资料草稿",
  );
  fireEvent.click(screen.getByRole("button", { name: "取消" }));
  expect(submit).toHaveBeenCalledTimes(1);
});

test("refresh restores only the unfinished library name, then confirmed save clears it", async () => {
  const submit = jest.fn().mockResolvedValue(undefined);
  const first = render(<KnowledgeFormDialog onSubmit={submit} />);
  fireEvent.click(screen.getByRole("button", { name: "新建知识库" }));
  fireEvent.change(screen.getByRole("textbox", { name: "名称" }), {
    target: { value: "结构资料草稿" },
  });
  first.unmount();
  const second = render(<KnowledgeFormDialog onSubmit={submit} />);
  fireEvent.click(screen.getByRole("button", { name: "新建知识库" }));
  expect(screen.getByRole("textbox", { name: "名称" })).toHaveValue(
    "结构资料草稿",
  );
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() => expect(submit).toHaveBeenCalledWith("结构资料草稿"));
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  second.unmount();
  render(<KnowledgeFormDialog onSubmit={submit} />);
  fireEvent.click(screen.getByRole("button", { name: "新建知识库" }));
  expect(screen.getByRole("textbox", { name: "名称" })).toHaveValue("");
});
