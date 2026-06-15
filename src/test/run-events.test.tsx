import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { mockAdminFetch, deferred, respondMock, streamMocks } from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Run events panel", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("renders operational run events inside the conversation instead of an inspector sidebar", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    expect(await screen.findByLabelText("会话侧边栏")).toBeInTheDocument();
    expect(screen.getByLabelText("Conversation workspace")).toBeInTheDocument();
    expect(screen.queryByLabelText("Run inspector")).not.toBeInTheDocument();
    expect(screen.queryByText("Tool Timeline")).not.toBeInTheDocument();
    const modelSelector = screen.getByTestId("assistant-selector-pill");
    expect(modelSelector).toHaveAccessibleName(/模型选择/);
    expect(modelSelector).toHaveTextContent("默认模型");
    expect(modelSelector).not.toHaveTextContent("OpenDesign Agent");
    expect(modelSelector).toBeDisabled();

    const conversation = screen.getByTestId("conversation-message-list");
    expect(screen.getByTestId("conversation-canvas")).toBeInTheDocument();
    expect(screen.getByTestId("composer-shell")).toBeInTheDocument();
    const runEvents = within(conversation).getByTestId("conversation-run-events");
    expect(runEvents).toHaveTextContent(/^正在思考\.\.\.$/);
    expect(runEvents.querySelector(".assistant-message-avatar")).not.toBeInTheDocument();
    expect(within(runEvents).queryByText("执行状态")).not.toBeInTheDocument();
    expect(within(runEvents).queryByText("运行状态")).not.toBeInTheDocument();
    expect(within(runEvents).getByText("正在思考...")).toBeInTheDocument();
    expect(within(runEvents).queryByText("流式生成中")).not.toBeInTheDocument();
    expect(within(runEvents).queryByText("0 个工具")).not.toBeInTheDocument();
    expect(within(runEvents).queryByRole("button", { name: "停止生成" })).not.toBeInTheDocument();
  });

  it("shows the current agent plan from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      todos: [
        { content: "Read s05 TodoWrite", status: "completed" },
        { content: "Implement planning tool", status: "in_progress" },
        { content: "Run verification", status: "pending" },
      ],
    };

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const plan = within(conversation).getByTestId("agent-todo-list");
    expect(within(plan).getByText("当前计划")).toBeInTheDocument();
    expect(within(plan).getByText("Read s05 TodoWrite")).toBeInTheDocument();
    expect(within(plan).getByText("已完成")).toBeInTheDocument();
    expect(within(plan).getByText("Implement planning tool")).toBeInTheDocument();
    expect(within(plan).getByText("进行中")).toBeInTheDocument();
    expect(within(plan).getByText("Run verification")).toBeInTheDocument();
    expect(within(plan).getByText("待处理")).toBeInTheDocument();
  });

  it("shows Deep Agents subagents from stream events", async () => {
    streamMocks.stream.subagents = new Map([
      ["call-1", { id: "call-1", name: "knowledge-researcher", status: "started" }],
      ["call-2", { id: "call-2", name: "rfem-engineer", status: "completed" }],
    ]);

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const subagentPanel = within(conversation).getByTestId("subagent-activity-panel");
    expect(within(subagentPanel).getByText("专业子代理")).toBeInTheDocument();
    expect(within(subagentPanel).getByText("knowledge-researcher")).toBeInTheDocument();
    expect(within(subagentPanel).getByText("rfem-engineer")).toBeInTheDocument();
    expect(within(subagentPanel).getByText("运行中")).toBeInTheDocument();
    expect(within(subagentPanel).getByText("已完成")).toBeInTheDocument();
  });

  it("shows MCP run snapshot from stream values", async () => {
    streamMocks.stream.values = {
      messages: [],
      mcp_snapshot: {
        enabled_mcp_servers: ["rfem"],
        enabled_tool_groups: ["rfem.read"],
      },
    };

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const snapshot = within(conversation).getByTestId("mcp-run-snapshot");
    expect(within(snapshot).getByText("本次运行快照")).toBeInTheDocument();
    expect(within(snapshot).getByText("1 个 server")).toBeInTheDocument();
    expect(within(snapshot).getByText("rfem")).toBeInTheDocument();
    expect(within(snapshot).getAllByText("run 级冻结")).toHaveLength(2);
  });

  it("shows MCP tool groups even when no MCP server is enabled", async () => {
    streamMocks.stream.values = {
      messages: [],
      mcp_snapshot: {
        enabled_mcp_servers: [],
        enabled_tool_groups: ["rfem.read"],
      },
    };

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const snapshot = within(conversation).getByTestId("mcp-run-snapshot");
    expect(within(snapshot).getByText("本次运行快照")).toBeInTheDocument();
    expect(within(snapshot).getByText("1 个 group")).toBeInTheDocument();
    expect(within(snapshot).getByText("rfem.read")).toBeInTheDocument();
  });

  it("formats object-shaped stream errors as readable alert text", async () => {
    streamMocks.stream.error = { message: "后端连接失败", code: "ECONNREFUSED" } as never;

    render(<ChatLayout />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("后端连接失败");
    expect(alert).not.toHaveTextContent("[object Object]");
  });

  it("submits approval rejection from the inline tool card", async () => {
    streamMocks.stream.interrupt = {
      id: "interrupt-mcp-1",
      namespace: ["tools"],
      value: {
        kind: "mcp_tool_approval",
        tool_name: "mcp__design__create_member_load",
        risk_level: "high",
        args: { member_id: 7, force: 9 },
        message: "DESIGN 高风险工具调用需要用户确认。",
        allowed_decisions: ["approve", "reject"],
      },
    };

    render(<ChatLayout />);

    expect(screen.queryByTestId("tool-approval-group")).not.toBeInTheDocument();
    expect(screen.queryByTestId("tool-approval-card")).not.toBeInTheDocument();
    const toolCard = await screen.findByTestId("tool-call-card");
    expect(within(toolCard).getByText("等待批准")).toBeInTheDocument();
    expect(within(toolCard).getByText("DESIGN 高风险工具调用需要用户确认。")).toBeInTheDocument();
    expect(within(toolCard).getByText(/"member_id": 7/)).toBeInTheDocument();
    fireEvent.click(within(toolCard).getByRole("button", { name: "拒绝" }));

    await waitFor(() => {
      expect(respondMock).toHaveBeenCalledWith(
        { type: "reject" },
        { interruptId: "interrupt-mcp-1", namespace: ["tools"] },
      );
    });
  });

  it("submits approval decisions from the inline AI Elements style tool card", async () => {
    streamMocks.stream.interrupt = {
      id: "interrupt-inline-approval",
      namespace: ["tools"],
      value: {
        kind: "mcp_tool_approval",
        tool_name: "mcp__rfem__create_model",
        risk_level: "high",
        args: { model_name: "工字钢梁_1m" },
        message: "RFEM 高风险工具调用需要用户确认。",
        allowed_decisions: ["approve", "reject"],
      },
    };

    render(<ChatLayout />);

    expect(screen.queryByTestId("tool-approval-group")).not.toBeInTheDocument();
    expect(screen.queryByTestId("tool-approval-card")).not.toBeInTheDocument();
    const toolCard = await screen.findByTestId("tool-call-card");
    expect(within(toolCard).getByText("mcp__rfem__create_model")).toBeInTheDocument();
    expect(within(toolCard).getByText("等待批准")).toBeInTheDocument();
    expect(within(toolCard).getByText("RFEM 高风险工具调用需要用户确认。")).toBeInTheDocument();
    expect(within(toolCard).getByText(/"model_name": "工字钢梁_1m"/)).toBeInTheDocument();

    fireEvent.click(within(toolCard).getByRole("button", { name: "接受" }));

    await waitFor(() => {
      expect(respondMock).toHaveBeenCalledWith(
        { type: "approve" },
        { interruptId: "interrupt-inline-approval", namespace: ["tools"] },
      );
    });
  });

  it("shows RFEM approval from interrupted thread summaries when the stream projection is empty", async () => {
    streamMocks.stream.threadId = "thread-rfem";
    streamMocks.threadsSearch.mockResolvedValue([
      {
        thread_id: "thread-rfem",
        status: "interrupted",
        values: { messages: [] },
        interrupts: {
          "task-tools": [
            {
              id: "interrupt-create-model",
              value: {
                kind: "rfem_tool_approval",
                tool_name: "mcp__rfem__create_model",
                risk_level: "high",
                args: { model_name: "工字钢梁_1m" },
                message: "RFEM 高风险工具调用需要用户确认。",
                allowed_decisions: ["approve", "edit", "reject"],
              },
            },
          ],
        },
      },
    ]);

    render(<ChatLayout />);

    expect(screen.queryByTestId("tool-approval-card")).not.toBeInTheDocument();
    const toolCard = await screen.findByTestId("tool-call-card");
    expect(within(toolCard).getByText("RFEM 高风险工具调用需要用户确认。")).toBeInTheDocument();
    expect(within(toolCard).getByText(/mcp__rfem__create_model/)).toBeInTheDocument();
    fireEvent.click(within(toolCard).getByRole("button", { name: "接受" }));

    await waitFor(() => {
      expect(respondMock).toHaveBeenCalledWith(
        { type: "approve" },
        { interruptId: "interrupt-create-model", namespace: undefined },
      );
    });
  });

  it("prevents duplicate approval responses and hides a consumed interrupt after submission", async () => {
    const approvalResponse = deferred<void>();
    respondMock.mockReturnValueOnce(approvalResponse.promise);
    streamMocks.stream.interrupt = {
      id: "interrupt-rfem-start",
      namespace: ["tools"],
      value: {
        kind: "rfem_tool_approval",
        tool_name: "mcp__rfem__start_rfem",
        risk_level: "high",
        args: {},
        message: "RFEM 高风险工具调用需要用户确认。",
        allowed_decisions: ["approve", "edit", "reject"],
      },
    };

    render(<ChatLayout />);

    const approvalCard = await screen.findByTestId("tool-call-card");
    const approveButton = within(approvalCard).getByRole("button", { name: "接受" });

    fireEvent.click(approveButton);
    fireEvent.click(approveButton);

    expect(respondMock).toHaveBeenCalledTimes(1);
    expect(approveButton).toBeDisabled();
    expect(within(approvalCard).getByRole("button", { name: "拒绝" })).toBeDisabled();

    await act(async () => {
      approvalResponse.resolve();
      await approvalResponse.promise;
    });

    await waitFor(() => {
      expect(screen.queryByTestId("tool-call-card")).not.toBeInTheDocument();
    });
  });

  it("clears stale approval cards without surfacing already-consumed interrupt errors", async () => {
    respondMock.mockRejectedValueOnce(
      new Error("Unknown or already-consumed interrupt: interrupt-rfem-start"),
    );
    streamMocks.stream.interrupt = {
      id: "interrupt-rfem-start",
      namespace: ["tools"],
      value: {
        kind: "rfem_tool_approval",
        tool_name: "mcp__rfem__start_rfem",
        risk_level: "high",
        args: {},
        message: "RFEM 高风险工具调用需要用户确认。",
      },
    };

    render(<ChatLayout />);

    const approvalCard = await screen.findByTestId("tool-call-card");
    fireEvent.click(within(approvalCard).getByRole("button", { name: "接受" }));

    await waitFor(() => {
      expect(screen.queryByTestId("tool-call-card")).not.toBeInTheDocument();
    });
    expect(screen.queryByText(/Unknown or already-consumed interrupt/)).not.toBeInTheDocument();
  });
});
