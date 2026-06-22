# First-turn thread title design

## Goal

Generate a persistent history title once the first assistant run finishes. The title must summarize the first user question together with the first assistant answer, rather than using the question alone.

## Existing flow

1. assistant-ui initializes the remote LangGraph thread when the first user message is sent.
2. assistant-ui listens for the first `runEnd` event and calls the remote thread-list adapter's `generateTitle` method once.
3. The desktop adapter sends the current messages to the separately registered `title` graph.
4. The adapter writes the returned title into the conversation thread's `metadata.title` field.
5. Historical conversation records read `metadata.title` when rendering the thread list.

The timing and persistence path already match the requirement. The defect is inside the title graph: it selects only the first `HumanMessage`, so the first `AIMessage` never contributes to the generated title.

## Design

Keep the existing separate title graph and thread metadata storage.

The title graph will extract a single first-turn pair from its message input:

- the first non-empty human message;
- the first non-empty AI message occurring after that human message.

Only this pair is sent to the title model. Later turns, system messages, and tool messages are excluded so a title cannot drift when more messages exist.

The title prompt will explicitly label the first user question and first assistant answer and request one concise title in the user's language. Existing normalization, Unicode length limit, retry behavior, and question-based fallback remain unchanged.

## Failure behavior

- If the title model fails twice, derive the fallback title from the first user question.
- If an unexpected title request contains no assistant answer, still derive a question-only title instead of failing the conversation or leaving history blank.
- Title generation failure must not alter or discard unrelated thread metadata.

## Testing

Use test-driven development:

1. Add a server test proving the prompt supplied to the model contains both the first question and first answer.
2. Add a server test proving later messages are excluded when selecting the first-turn pair.
3. Update the desktop adapter test so the title graph request contains both human and AI messages and the returned title is persisted to `metadata.title`.
4. Run the focused Python and TypeScript tests, then the relevant agent-server and desktop-host test suites.

## Scope

No new graph, database field, UI state, or title lifecycle is introduced. Manual thread rename, archive state, custom metadata, and existing thread history behavior remain unchanged.
