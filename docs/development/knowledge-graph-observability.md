# Knowledge Graph Researcher Observability

`knowledge-graph-researcher` is a dictionary subagent run below a parent `task` run. Inspect it in LangSmith by the subagent name, then keep the root trace ID, parent `task` run and `thread_id` together when investigating one user request.

## Fields to inspect

- Agent model-call count and the separate `GraphCypherQAChain` model-call count.
- Per-tool call count for the five fixed knowledge tools.
- Retry count, but only when the official provider/client emits it. An absent retry field is unknown, not zero.
- Total input tokens, output tokens, total tokens, cost and elapsed time.
- Terminal status or exception, including hard call-limit exceptions.
- Timestamp of the last external call, including Neo4j, embedding and chat-model calls.

The repository does not inject a second tracing protocol. Local tests pass sanitized execution summaries to the deterministic evaluators in `apps/agent-server/tests/evals/knowledge_graph/`; an official LangSmith evaluation target must expose the same fields from the trace after its actual shape has been inspected.

## Initial alert thresholds

| Severity | Condition |
| --- | --- |
| Critical | Agent model calls exceed 4. |
| Critical | One named knowledge tool executes more than once. |
| Critical | Knowledge-tool executions exceed 2. |
| Critical | A descendant call starts after timeout, cancellation or hard-limit terminal time. |
| Critical | Elapsed time exceeds 180 seconds. |
| Critical | Total tokens exceed 60,000. |
| Warning | Total tokens exceed 30,000. |
| Warning | Cost or p95 latency is more than twice the recorded stable baseline. |
| Warning | `no_evidence` exceeds 15% for answerable Chunk cases. |

The 60,000-token ceiling is intentionally far below the observed 346,385,521-token incident. It is a regression boundary rather than a claim about a provider's billable accounting. Keep provider retry data observational unless the official client exposes it.

## Operating procedure

1. Filter to the affected thread and root trace; locate the `knowledge-graph-researcher` child run.
2. Compare every tool/model count and terminal timestamp to the limits above.
3. Inspect tool output status and evidence presence before judging answer quality. `success` must include evidence or Cypher records; `no_evidence` is expected for the current empty Entity and Community datasets.
4. Run the local regression suite before changing the retrieval contract:

   ```powershell
   cd D:\AI\Opendesign\apps\agent-server
   uv run python -m pytest tests/evals/test_knowledge_graph_eval.py -q
   ```

5. When `LANGSMITH_API_KEY` and a funded model account are available, create or reuse the `opendesign-knowledge-graph-v1` dataset, run one experiment named with the current git SHA, attach the deterministic evaluators and record its URL and metric summary in `docs/DEVELOPMENT_TESTING.md`.

Automatic notification-channel delivery is an operations deployment task; it is not provided by this repository change.
