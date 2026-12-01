import {
  defineToolkit,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import { RunCommandToolUI } from "./run-command-tool-ui";
import { ReadFileToolUI, WriteFileToolUI } from "./file-content-tool-ui";
import { EditFileToolUI } from "./edit-file-tool-ui";
import { QueryResultsToolUI } from "./query-results-tool-ui";
import { UserInputToolUI } from "./user-input-tool-ui";
import { WebReadToolUI } from "./web-read-tool-ui";
import { KnowledgeSearchToolUI } from "./knowledge-search-tool-ui";
export function createToolUIToolkit({
  TaskToolUI,
  TodoToolUI,
}: {
  TaskToolUI: ToolCallMessagePartComponent;
  TodoToolUI: ToolCallMessagePartComponent;
}) {
  return defineToolkit({
    execute: { type: "backend", render: RunCommandToolUI },
    read_file: { type: "backend", render: ReadFileToolUI },
    write_file: { type: "backend", render: WriteFileToolUI },
    edit_file: { type: "backend", render: EditFileToolUI },
    ls: { type: "backend", render: QueryResultsToolUI },
    glob: { type: "backend", render: QueryResultsToolUI },
    grep: { type: "backend", render: QueryResultsToolUI },
    web_search: { type: "backend", render: WebReadToolUI },
    web_fetch: { type: "backend", render: WebReadToolUI },
    search_knowledge: { type: "backend", render: KnowledgeSearchToolUI },
    task: { type: "backend", render: TaskToolUI },
    request_user_input: { type: "backend", render: UserInputToolUI },
    request_user_input_async: { type: "backend", render: UserInputToolUI },
    write_todos: { type: "backend", render: TodoToolUI },
  });
}
