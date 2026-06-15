import { chromium } from '@playwright/test';
import fs from 'node:fs/promises';
import path from 'node:path';

const outDir = path.resolve('output/verification');
await fs.mkdir(outDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const logs = [];
page.on('console', (msg) => {
  if (['error', 'warning'].includes(msg.type())) logs.push(`${msg.type()}: ${msg.text()}`);
});
page.on('pageerror', (err) => logs.push(`pageerror: ${err.message}`));

const fail = async (message) => {
  await page.screenshot({ path: path.join(outDir, 'model-selector-failure.png'), fullPage: true });
  await browser.close();
  throw new Error(message);
};

await page.goto('http://127.0.0.1:1420', { waitUntil: 'networkidle', timeout: 30000 });

const selector = page.getByRole('button', { name: /模型选择/ });
await selector.waitFor({ timeout: 10000 });
const triggerBefore = await selector.innerText();
if (triggerBefore.includes('OpenDesign Agent')) await fail('Model selector still shows OpenDesign Agent.');
if (!/默认模型|GPT|DeepSeek|未配置模型|模型加载中/.test(triggerBefore)) {
  await fail(`Unexpected selector trigger text: ${triggerBefore}`);
}
await page.screenshot({ path: path.join(outDir, 'model-selector-header.png'), fullPage: true });

await selector.click();
const dialog = page.getByRole('dialog', { name: '选择模型' });
await dialog.waitFor({ timeout: 10000 });
const hasOpenAI = await dialog.getByRole('group', { name: 'OpenAI' }).count();
const hasDeepSeek = await dialog.getByRole('group', { name: 'DeepSeek' }).count();
const modelCount = await dialog.getByRole('option').count();
if (hasOpenAI === 0 || hasDeepSeek === 0) {
  await fail(`Expected OpenAI and DeepSeek groups, got OpenAI=${hasOpenAI}, DeepSeek=${hasDeepSeek}.`);
}
if (modelCount < 5) await fail(`Expected at least 5 model options, got ${modelCount}.`);
await page.screenshot({ path: path.join(outDir, 'model-selector-dialog.png'), fullPage: true });

await dialog.getByRole('searchbox', { name: '搜索模型' }).fill('deepseek');
await page.waitForTimeout(200);
const deepseekVisible = await dialog.getByRole('option', { name: /DeepSeek V4 Pro/ }).isVisible();
const gptVisible = await dialog.getByRole('option', { name: /GPT-5\.5/ }).isVisible().catch(() => false);
if (!deepseekVisible || gptVisible) {
  await fail(`Search filtering failed. DeepSeek visible=${deepseekVisible}, GPT visible=${gptVisible}.`);
}
await page.screenshot({ path: path.join(outDir, 'model-selector-filtered.png'), fullPage: true });

await dialog.getByRole('option', { name: /DeepSeek V4 Pro/ }).click();
await page.waitForTimeout(150);
const triggerAfter = await selector.innerText();
if (!triggerAfter.includes('DeepSeek V4 Pro')) await fail(`Selection did not update trigger: ${triggerAfter}`);

const capturedPosts = [];
await page.route('http://127.0.0.1:2024/**', async (route) => {
  const req = route.request();
  if (req.method() === 'POST') {
    capturedPosts.push({ url: req.url(), body: req.postData() || '' });
    await route.abort();
    return;
  }
  await route.continue();
});

await page.getByTestId('conversation-input').fill('浏览器验收：不要真实提交');
await page.getByTestId('conversation-send').click();
await page.waitForTimeout(1000);
const modelPayload = capturedPosts.find((req) => req.body.includes('"model":"deepseek:deepseek-v4-pro"'));
if (!modelPayload) await fail(`No POST payload included runtime context model. Captured ${capturedPosts.length} POST requests.`);
if (!modelPayload.body.includes('deepseek:deepseek-v4-pro')) {
  await fail(`runtime context payload did not include selected DeepSeek model: ${modelPayload.body}`);
}

await page.setViewportSize({ width: 390, height: 844 });
await page.reload({ waitUntil: 'networkidle', timeout: 30000 });
await page.getByRole('button', { name: /模型选择/ }).waitFor({ timeout: 10000 });
await page.screenshot({ path: path.join(outDir, 'model-selector-mobile.png'), fullPage: true });

const result = {
  url: page.url(),
  triggerBefore,
  triggerAfter,
  providerGroups: ['OpenAI', 'DeepSeek'],
  modelCount,
  capturedPayloadIncludesRuntimeContextModel: true,
  screenshotDir: outDir,
  consoleIssues: logs,
};
console.log(JSON.stringify(result, null, 2));
await browser.close();
