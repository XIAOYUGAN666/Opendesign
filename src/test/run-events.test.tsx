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
    expect(modelSelector).toHaveTextContent("自动路由");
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
      agent_todos: [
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

  it("shows background task progress from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      background_tasks: [
        {
          id: "bg_1",
          tool_name: "task",
          summary: "Inspect project setup",
          status: "running",
        },
        {
          id: "bg_2",
          tool_name: "task",
          summary: "Check docs",
          status: "completed",
          output: "Done",
        },
      ],
    } as never;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const backgroundTasks = within(conversation).getByTestId("background-task-list");
    expect(within(backgroundTasks).getByText("后台任务")).toBeInTheDocument();
    expect(within(backgroundTasks).getByText("Inspect project setup")).toBeInTheDocument();
    expect(within(backgroundTasks).getByText("后台运行中")).toBeInTheDocument();
    expect(within(backgroundTasks).getByText("Check docs")).toBeInTheDocument();
    expect(within(backgroundTasks).getByText("后台已完成")).toBeInTheDocument();
  });

  it("shows team members and recent teammate messages from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      team_members: [
        {
          name: "alice",
          role: "backend reviewer",
          status: "active",
        },
      ],
      team_messages: [
        {
          id: "team_msg_1",
          from_agent: "alice",
          to_agent: "lead",
          msg_type: "result",
          content: "Schema review complete.",
        },
      ],
    } as never;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const teamPanel = within(conversation).getByTestId("team-member-list");
    expect(within(teamPanel).getByText("队友")).toBeInTheDocument();
    expect(within(teamPanel).getAllByText("alice").length).toBeGreaterThan(0);
    expect(within(teamPanel).getByText("backend reviewer")).toBeInTheDocument();
    expect(within(teamPanel).getByText("协作中")).toBeInTheDocument();
    expect(within(teamPanel).getByText("Schema review complete.")).toBeInTheDocument();
  });

  it("shows team protocol requests from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      team_protocols: [
        {
          request_id: "team_req_1",
          type: "shutdown",
          sender: "lead",
          target: "alice",
          status: "pending",
          payload: "Please stop gracefully.",
        },
      ],
    };

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const teamPanel = within(conversation).getByTestId("team-member-list");
    expect(within(teamPanel).getByText("协议")).toBeInTheDocument();
    expect(within(teamPanel).getByText("team_req_1")).toBeInTheDocument();
    expect(within(teamPanel).getByText("shutdown")).toBeInTheDocument();
    expect(within(teamPanel).getByText("等待响应")).toBeInTheDocument();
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
