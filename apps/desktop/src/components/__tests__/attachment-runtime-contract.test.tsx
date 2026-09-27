import { execFileSync } from "node:child_process";
import path from "node:path";

test("explicit adapter and real useStreamRuntime preserve file-only content through edit", () => {
  const result = JSON.parse(
    execFileSync(
      process.execPath,
      [path.join(__dirname, "attachment-runtime.fixture.mjs")],
      { encoding: "utf8", timeout: 15000 },
    ),
  );
  expect(result.capability).toBe(true);
  expect(result.pendingCount).toBe(1);
  expect(result.messages).toHaveLength(1);
  const file = result.messages[0].content.find(
    (p: { type: string }) => p.type === "file",
  );
  expect(file).toMatchObject({
    sourceType: "id",
    data: "attachment-1",
    filename: "说明.pdf",
  });
  expect(result.edit.attachments[0].content).toEqual([file]);
});

test("official file ID conversion preserves the durable reference on reload", () => {
  // Run the actual ESM distribution, not a Jest replacement of the converter.
  const result = JSON.parse(
    execFileSync(
      process.execPath,
      [
        "--input-type=module",
        "-e",
        `
    import { convertLangChainBaseMessage } from '@assistant-ui/react-langchain';
    const message = convertLangChainBaseMessage({
      id: 'message-1', _getType: () => 'human',
      content: [{ type: 'file', source_type: 'id', id: 'attachment-1',
        mime_type: 'application/pdf', filename: '结构说明.pdf', metadata: { filename: '结构说明.pdf' } }],
    });
    process.stdout.write(JSON.stringify(message));
  `,
      ],
      { encoding: "utf8" },
    ),
  );
  expect(result.content).toEqual([
    {
      type: "file",
      sourceType: "id",
      data: "attachment-1",
      mimeType: "application/pdf",
      filename: "结构说明.pdf",
    },
  ]);
  expect(result.attachments ?? []).toHaveLength(0);
});
