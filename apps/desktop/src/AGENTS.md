# Desktop Frontend 作用域说明

适用于 <code>apps/desktop/src/**</code>。修改前必须阅读[Frontend 工程规范](../docs/frontend-engineering.md)和[Desktop 当前架构](../docs/architecture.md)；新增或调整 AppShell、Route、Feature、navigation 或 Workbench boundary 时继续阅读[Frontend 目标架构](../docs/frontend-target-architecture.md)。

## 职责

- React/Vite 只拥有用户意图、UI composition、assistant-ui presentation 与 approval/resume submission。
- 不执行 model/tool，不管理 local process，不直接访问工程软件，不复制 LangGraph 或 Provider 权威 state。
- assistant-ui 拥有 conversation presentation；Agent Server 拥有 thread/run/checkpoint/interrupt；Tauri 拥有 process/readiness/log。

## 依赖与共置

- dependency direction 是 app -> features -> shared。
- shared root 不 import feature/app；feature 不 import app 或其他 feature；cross-feature composition 在 app。
- code 默认放所属 feature；只有真实稳定跨 feature 复用后提升 shared。
- request/client/schema/hook 与所属 feature/api 共置；component 不临时创建 client 或 request。
- test case 放最近 __tests__/；src/testing 只放 shared setup/fixture/mock/utility。
- 不提前创建空目录，不建立隐藏 dependency 的大型 barrel。

## 技术与状态

- 保持 React 19、TypeScript strict、Vite、Tailwind CSS v4、shadcn/ui + Base UI、assistant-ui、react-markdown、Zustand、Vitest/Testing Library/jsdom。
- 未经 ADR 不增加第二套 UI、style、Markdown renderer、global state 或 unit-test stack。
- runtime external data 必须 validation；TypeScript type 不构成 trust boundary。
- component state 保持局部；Zustand 只放 genuine application/feature client state。
- server cache、form、URL 与 assistant-ui state 使用各自 owner，不塞进 global store。

## Component、security 与 error

- shared component feature-agnostic；Base UI/shadcn wrapper 统一 accessibility、token、variant 与 test。
- assistant-ui 使用 official primitive/runtime/adapter，不复制 chat/stream protocol。
- component 不拼 raw Tauri invoke；使用集中 typed、runtime-validated IPC adapter。
- user/model Markdown 使用安全 renderer、URL allowlist 与 sanitization，不传不可信 raw HTML。
- Frontend authentication/RBAC/PBAC 只用于 UX，不替代 backend/IPC authorization。
- user-facing error 与 diagnostic log 分离，不泄露 credential、token、path 或 environment。

## 验证

根据 package.json 实际 script 运行至少：

~~~powershell
npm run typecheck
npm test
npm run build
~~~

涉及 shared visual component/theme 时还运行 Storybook build；只有已配置的 lint/format/E2E script 才能宣称通过。
