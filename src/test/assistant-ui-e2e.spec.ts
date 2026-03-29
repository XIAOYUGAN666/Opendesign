import { test } from '@playwright/test';

const e2eRealRuntime = Boolean(
  (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env?.E2E_REAL_RUNTIME,
);

test.describe('assistant-ui e2e', () => {
  test('create-chat-stream-history cycle', async ({ page }) => {
    test.skip(!e2eRealRuntime, '未启用真实依赖 E2E 环境');

    await page.goto('http://localhost:1420');

    // assistant-ui composer selector follows common contenteditable role. If project customizes the thread slots,
    // this selector should be updated in T024 follow-up.
    const composer = page.locator('[contenteditable="true"]').first();
    await composer.click();
    await page.keyboard.type('请给我一个可恢复的会话测试');
    await page.keyboard.press('Enter');

    await page.waitForTimeout(1500);
    await page.reload();
    await page.waitForTimeout(1200);

    // Verify message history can be recovered after reload.
    await page.getByText('请给我一个可恢复的会话测试').first().waitFor({ timeout: 10000 });
  });
});
