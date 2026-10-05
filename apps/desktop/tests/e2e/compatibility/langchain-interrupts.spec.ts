import { expect, test, type Request } from "@playwright/test";

const optionIds = ["deny", "once", "thread"] as const;

function resumePayload(request: Request): unknown | undefined {
  if (request.method() !== "POST") return undefined;
  if (!/\/threads\/[^/]+\/commands$/u.test(new URL(request.url()).pathname)) {
    return undefined;
  }
  const body = request.postDataJSON() as {
    method?: unknown;
    params?: {
      response?: unknown;
      responses?: Array<{ interrupt_id?: unknown; response?: unknown }>;
    };
  };
  if (body.method !== "input.respond") return undefined;
  if (Array.isArray(body.params?.responses)) {
    return Object.fromEntries(
      body.params.responses.flatMap((item) =>
        typeof item.interrupt_id === "string"
          ? [[item.interrupt_id, item.response]]
          : [],
      ),
    );
  }
  return body.params?.response;
}

for (const optionId of optionIds) {
  test(`round-trips the ${optionId} host option through one interrupt`, async ({
    page,
  }) => {
    const resumes: unknown[] = [];
    page.on("request", (request) => {
      const payload = resumePayload(request);
      if (payload !== undefined) resumes.push(payload);
    });

    await page.goto("/");
    await page.getByRole("button", { name: "开始单项审批" }).click();
    await expect(page.getByTestId("single-interrupt-id")).not.toHaveText("");
    const interruptId = await page
      .getByTestId("single-interrupt-id")
      .textContent();
    expect(interruptId).not.toBeNull();

    await page.getByRole("button", { name: optionId }).click();
    await expect(page.getByTestId("received-responses")).toContainText(
      JSON.stringify({
        interrupt_id: interruptId,
        decisions: [{ tool_call_id: "single", option_id: optionId }],
      }),
    );
    await expect(page.getByTestId("pending-count")).toHaveText("0");
    await expect(page.getByTestId("single-option-controls")).toHaveCount(0);
    expect(resumes).toEqual([
      {
        interrupt_id: interruptId,
        decisions: [{ tool_call_id: "single", option_id: optionId }],
      },
    ]);
  });
}

test("resumes every parallel interrupt in one respondAll call", async ({
  page,
}) => {
  const resumes: unknown[] = [];
  page.on("request", (request) => {
    const payload = resumePayload(request);
    if (payload !== undefined) resumes.push(payload);
  });

  await page.goto("/");
  await page.getByRole("button", { name: "开始并行审批" }).click();
  await expect(page.getByTestId("pending-count")).toHaveText("2");
  await page.getByRole("button", { name: "一次提交全部审批" }).click();
  await expect(page.getByTestId("pending-count")).toHaveText("0");
  await expect(page.getByTestId("received-count")).toHaveText("2");
  expect(resumes).toHaveLength(1);
  const responsesById = resumes[0] as Record<
    string,
    { decisions: { option_id: string }[] }
  >;
  expect(Object.keys(responsesById)).toHaveLength(2);
  expect(
    Object.values(responsesById).map(
      (response) => response.decisions[0]!.option_id,
    ),
  ).toEqual(expect.arrayContaining(["once", "thread"]));
});
