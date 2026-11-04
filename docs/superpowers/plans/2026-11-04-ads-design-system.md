# ADS 设计系统三步实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. 用户已授权在当前会话、当前分支执行；不创建分支或 worktree。最新授权是在全部任务和验收完成后提交并推送当前远程分支；验收过程中不提交。

**Goal:** 按 Foundations 文档与独立基础代码 → Components 文档与完整基础组件代码 → 项目采用文档与现有全前端接入的顺序，建立长期可维护的 ADS 设计系统。

**Architecture:** 依赖方向为基础 → 共享组件 → 业务页面。官方冻结来源生成 token 参考与 CSS，当前 `globals.css` 接入基础，`components/ui` 持有普通控件样式与变体；业务只组合真实功能和选择公共变体。`next-themes`、Base UI、assistant-ui 与实际业务 owner 保持既有职责，不引入 Atlaskit 组件运行时或平行主题／消息状态。

**Tech Stack:** 当前 Next.js App Router static export、React、Tailwind CSS v4、shadcn `base-nova`／Base UI、Lucide、assistant-ui、Node 构建脚本、Jest／Testing Library、Playwright、Windows Tauri WebView。

**Spec:** [主 Spec](../specs/2026-11-03-ads-design-system-design.md)、[ADS 覆盖附件](../specs/2026-11-03-ads-design-system-coverage.md)、[token 来源附件](../specs/2026-11-03-ads-token-inventory.md)。执行者必须同时阅读，不能用本计划删减其完整目录和逐项说明要求。

**Status:** 已按用户后续授权在当前分支执行三步实现；自动化及真实壳层证据见项目采用文档。完整原生 IME／剪贴板与实时运行验收仍未完成，本次 API readiness 超时，不能将整个原生验收标为完成。

## Global Constraints

- 三步均同步完成本层文档、代码和验证；基础或适用基础组件未实现／未验证时，不得宣称相应步骤完成或将其默默推给第三步。
- 三份长期设计文档固定为 `apps/desktop/docs/design-system-foundations.md`、`design-system-components.md`、`design-system.md`。全量 token 说明在第一份分类附录；不另拆平行规范或人工数值表。
- 前端细节优先参考 ADS Foundation／Usage／Accessibility；区分官方要求、推荐、示例、实验分支和项目适配。不以 MCP 随包目录或一次导航计数代替官网正文核对。
- 采用官方 token 语义与可复现版本值；623 个 CSS 名称是既有候选产物记录，不是稳定公开 token 总数，不是覆盖上限。
- 字体采用 Atlassian Sans／Atlassian Mono；官方字重包含 653，不替换为 700；中文实际 fallback 和字体许可须核验，不恢复 Noto Sans SC／Geist Mono 主方案。
- 普通组件使用现有 shadcn／Base UI 源码和公开组合；通用图标使用 Lucide；不安装 Atlaskit UI 组件包，不引入第二套组件、主题 store 或业务状态。
- 操作反馈在应用内容视区中上方、水平居中；其机制按 Spec 第 9 节的官方依据，位置适配不豁免生命周期、动作、分组和可访问性。
- 保留布局 A、真实内容、功能、操作分组和业务组件组成形式。允许重做共享控件皮肤，不擅自把卡片改列表、改变阅读器双栏或更换聊天组织。
- assistant-ui 的 Runtime／Provider、消息／工具结构、流式、输入、附件、引用、审批／恢复、滚动和会话切换机制保持不变；仅通过现有样式入口适度映射。
- 不改 Backend、Tauri 产品权限、API／IPC／MCP contract、模型或工程软件执行语义。不以视觉改造绕过真实 owner 的成功确认与业务 gate。
- 不生成可浏览预览、产品复刻页、组件展厅或新产品路由。状态样例是自动化测试对真实源码的挂载，不是另做一套 UI。
- 当前工作树含大量既有 tracked／untracked 修改。不得 reset、stash、clean、整批覆盖、全仓格式化、stage 或提交无关文件。计划编写不产生产品修改；后续执行前记录所触及文件基线。
- 执行各步共享修改时检查受影响的已有调用。第一、二步可能自然改变当前外观，不能声称第三步之前界面绝不变化；主动业务迁移在第三步。
- 任务完成后更新 graphify；文档门禁从仓库根执行。测试数据／浏览器 fixture／原生 fixture／真实产品验收分开报告，未执行不能写通过。

## Review Focus

1. **来源漏项或错用主题值：** 别名、UNSAFE、弃用、品牌／实验项不得混成稳定公共 API，示例值不冒充真实 Light／Dark 值；由任务 1 的同源生成及负例测试固定。
2. **字体加载失败及混排：** 断网静态导出、中文／英文／公式／代码混排、系统主题切换仍可读，不再使用旧主字体；由任务 2 的字体和主题测试固定。
3. **共享控件遇到组合状态：** 同时 selected＋focus、mixed、invalid＋disabled、长中文和 icon-only 的非颜色线索／键盘不能丢；由任务 3～8 的组件测试和任务 9 的真实 CSS 渲染固定。
4. **Portal 与异步反馈竞争：** Modal 内 Select/Menu、Toast 出现、鼠标／键盘暂停计时和后台安装仍遵循同一 owner，关闭浮层不批准操作；由任务 6、8、12、13 的测试固定。
5. **页面漏迁与聊天行为回归：** 所有实际路由／调用都应登记，局部覆盖不能留下第二套皮肤；长会话、IME、草稿、审批和只读子会话行为保持；由任务 10～15 的审计与回归固定。

## 范围与当前源码证据

这是一个有三层依赖的设计系统，使用单份计划串行推进，不拆成可以独立改皮肤的三个项目。各层内部按任务验收；共享源码任务不同时写同一 owner。

2026-11-04 只读核对：`components.json` 为 `base-nova`、CSS variables、Lucide；UI 目录有 36 个顶层 TSX 文件；产品组件目录有 147 个非测试 TSX 文件，此数字仅作盘点线索。`layout.tsx` 当前使用 `next/font/google` 的 Noto／Geist，`globals.css` 已有大量定制语义变量；Button 已有 `soft-selected`、`catalog-action`，Toast 默认仍是 `timeout=3600`、`limit=5` 并带自定堆叠样式，均不能无审查保留为 ADS 标准。

实际路由有 `/`、`/knowledge`、`/plugins`、`/plugins/skills`，聊天使用 `(chat)/@sidepanel`。现有文档部分仍写 `@artifact`，执行时按源码更正准确引用，不在本任务中重构路由。未找到独立设置路由，不新增设置入口；已有弹窗／原生窗口操作按真实 owner 盘点。

参考入口：[ADS Foundations](https://atlassian.design/foundations)、[Components](https://atlassian.design/components)、[All tokens](https://atlassian.design/components/tokens/all-tokens)、[Use tokens in code](https://atlassian.design/foundations/tokens/use-tokens-in-code)、[shadcn Theming](https://ui.shadcn.com/docs/theming)、[Base Button](https://ui.shadcn.com/docs/components/base/button)、[assistant-ui 文档索引](https://www.assistant-ui.com/llms.txt)。官方 `setGlobalTheme` 是 Atlassian 栈的初始化方案，本项目按已确认技术栈输出 CSS、复用唯一 `next-themes`；不同时启用两个主题初始化器。

## 文件与接口地图

以下路径除特殊说明均相对于 `apps/desktop`；计划本身不创建这些产品文件。

| 文件／范围                                                                                                           | 本次职责                                                                                                                                    |
| -------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `design-system/source.json`（新）                                                                                    | 唯一来源清单：官方版本、archive／字体资产 SHA-256、许可、公开指南 URL／捕获日期／正文 hash、阶段和选用的官方特性路径；不持有第二份 token 值 |
| `design-system/vendor/atlassian-tokens-20.9.0.tgz`、`design-system/vendor/LICENSE.atlaskit-tokens`（新）             | 官方来源归档与许可，用于离线可重现生成；不导入产品运行时                                                                                    |
| `design-system/tokens.zh-CN.json`（新）                                                                              | 以官方名称为 key 的中文用途／限制／本地适配注释，无自维护主题值                                                                             |
| `design-system/token-reference.generated.json`（生成）                                                               | 官方 metadata 与真实主题值合并后的开发参考；不被产品页面整包 import                                                                         |
| `scripts/generate-design-system.mjs`、`scripts/__tests__/generate-design-system.test.mjs`（新）                      | 同源生成 CSS／参考 JSON／Foundations 内 token 附录，`--check` 检查漂移；沿用现有生成脚本模式                                                |
| `src/styles/foundations.generated.css`（生成）、`src/styles/fonts.css`（新）                                         | 主题及非颜色基础变量、实际官方字体 face；基础不依赖业务组件                                                                                 |
| `public/fonts/atlassian/{atlassian-sans,atlassian-mono}.woff2`、`public/fonts/atlassian/LICENSE`（新）               | 已核准官方字体资产与许可；文件名是本地命名，来源和真实 family／axis 由清单追溯                                                              |
| `src/app/globals.css`、`src/app/layout.tsx`                                                                          | 唯一全局 CSS／字体接入口；保留 Provider 拓扑及 Light／Dark／System                                                                          |
| `design-system/components.catalog.json`（新）                                                                        | 全部官方组件条目到基础代码／组合／工具／弃用／受限项的去向；区别于项目根 `components.json`，不复制 props schema                             |
| `src/components/ui/*.tsx`                                                                                            | 36 个现有 owner 逐项处理，缺少的适用基础控件按下表补齐；保留上游 contract                                                                   |
| `design-system/adoption.json`（新）                                                                                  | 实际前端文件／路由／调用审计、业务接入与样式例外；不是运行时状态                                                                            |
| `scripts/check-design-system.mjs`、`scripts/__tests__/check-design-system.test.mjs`（新）                            | 分阶段检查目录覆盖、文档／源码连接和采用漏项，识别并解释例外                                                                                |
| `docs/design-system-foundations.md`、`docs/design-system-components.md`（新）、`docs/design-system.md`（第三步重写） | 三份长期规范；按对应步骤同步交付                                                                                                            |
| `tests/e2e/fixtures/design-system-cases.tsx`、`design-system.ts`（新）                                               | 真实基础组件状态用例与 Playwright 加载 fixture；复用已安装 webpack／TS loader，无独立页面或服务                                             |
| `tests/e2e/design-system.spec.ts`（新）、既有 Jest／E2E                                                              | 真实 CSS 下的状态、对比、字体、交互和页面接入证据                                                                                           |

### 共用生成与检查接口

- `buildArtifacts({ releaseDir, source, annotations, foundationsMarkdown }): Promise<Map<string, string>>`，在 `generate-design-system.mjs` 导出供 Node 测试使用。输入为已校验官方归档的解压目录与本地说明；输出 key 是上表三个生成目标的 Desktop 相对路径。JSON 类型从官方 metadata 字段与主题产物读取，禁止另手写 token 名称 union 或主题值清单。
- CLI：`node scripts/generate-design-system.mjs` 写派生产物；`--check` 只读，内容不一致、缺中文说明或来源校验失败时非零退出。归档先验 hash 再解压到本脚本拥有的临时目录；不覆盖未知目录、不用临时文件当长期来源。
- `checkDesignSystem({ phase, root }): Promise<{ errors: string[] }>`，在 `check-design-system.mjs` 导出；`phase` 为 `foundations | components | adoption`。每项错误含责任文件和缺口，CLI 有错误非零退出。
- `package.json` 增加 `generate:design-system` 和 `check:design-system`，分别映射到上述脚本；按需传 `--phase`。文档与表结构检查不宣称证明真实视觉或可访问性。
- catalog 每条含 `id`、`sourceUrl`、`kind`、`ownerFiles`、`documentAnchor`、`verificationFiles`、`officialPhase`、`localStatus`、`reason`；`kind` 区分 `foundation / ui / composition / tooling / deprecated / restricted`。`localStatus` 沿用仓库四类实现状态，未核验另记，不另造状态机。
- adoption 每条含实际 `file`、`routeOrSurface`、`componentUses`、`verificationFiles`、`status`；例外含 `file`、`rule`、`reason`、`source`、`exitCondition`。机器清单不含 secret、完整路径或业务数据。

---

## 第一步：Foundations 文档与独立基础代码

### Task 1：冻结官方来源，交付全量 token 与对应中文说明

**Files:** Create 上表 `design-system/source.json`、vendor、`tokens.zh-CN.json`、generator／Node tests、生成 CSS／参考 JSON、`docs/design-system-foundations.md`；Modify `package.json`。职责为 Desktop Frontend 构建基础与 documentation/testing。

**Interfaces:** Consumes 官方 metadata、真实主题产物、Spec 第 12.1 节；Produces `buildArtifacts`、`generate:design-system` 和可被下一任务 import 的 CSS。20.9.0 为既有候选；本计划选它作为初始可重现基线，不自动升级 `latest`。

- [x] **1. 核对并取得官方源。** 从官方 registry 取得 `@atlaskit/tokens@20.9.0` 归档，核对既有 SHA-256 `423b7f2817d6bacc9da257a818d3248ec9980d40a0b371e31ffa75329c980d0f`、包版本和 Apache-2.0 许可；与官网和 metadata 对账，记录指南差异与特性条件。若不一致，停止冻结并报告差异，不改 hash 假装匹配。不能依赖本机 visualization／废弃预览目录。
- [x] **2. 写失败测试。** `generate-design-system.test.mjs` 覆盖：`reads_metadata_and_actual_theme_values`、`rejects_source_hash_or_version_mismatch`、`does_not_promote_exampleValue_to_theme_value`、`requires_each_public_token_usage_annotation`、`preserves_alias_deprecated_and_experimental_classification`、`check_mode_detects_css_and_doc_drift`。测试将临时来源记录的一个真实主题值／分类／中文说明分别破坏，断言错误指向相应 token；不将当前数量当恒定 API 总量。
- [x] **3. 验证测试先失败。** 在 Desktop 运行 `node --test scripts/__tests__/generate-design-system.test.mjs`；初次应因缺少生成器／产物失败，不能因网络或未安装无关包而制造 RED。
- [x] **4. 实现同源生成。** 读取归档内 `dist/cjs/entry-points/token-metadata.codegen.js` 的 `tokens` 及 `artifacts/themes/atlassian-{light,dark,spacing,shape,typography,motion}.js`。从官方声明和 metadata 建立对应，不仅用字符串替换猜 typed 名称。保留别名、UNSAFE、实验、品牌和弃用分类，不激活其全部值。输出 `.dark`／`:root` 及共享主题变量，保持 motion keyframes／相互引用完整；官方来源值不手抄。运行时只加载派生 CSS，不加载归档代码或完整描述 JSON。
- [x] **5. 同步 Foundations 正文与完整附录。** 全部公开 token 逐项整理中文用途、真实值／主题、场景／限制、配对／状态、调用、版本／阶段、采用状态；由生成器维护有标记的附录区块，正文人工维护官方原则。空说明／通用占位文本不能算完成；确无官方指导时记缺口与相邻来源，不补造规则。
- [x] **6. 验证 GREEN 与离线重现。** 执行同一 Node 测试、`pnpm run generate:design-system`、`pnpm run generate:design-system -- --check`；在禁止联网条件下从已纳入来源再生成，内容应一致。记录候选来源到正式基线的差异，完整公开目录较 623 名增加时同步纳入，而非丢弃。

### Task 2：接入主题、官方字体与全部基础规则，验收第一步

**Files:** Create `src/styles/fonts.css`、官方字体与许可、`scripts/check-design-system.mjs`／就近 Node tests；Modify `src/app/globals.css`、`layout.tsx`、`src/app/__tests__/{typography-css.test.ts,layout.test.tsx}`、`src/components/__tests__/theme-provider.test.tsx`、`tests/e2e/typography.spec.ts`、`docs/design-system-foundations.md`、Desktop 文档入口／`frontend-engineering.md` 的受影响引用及 `docs/README.md`。不重写项目采用文档。

**Interfaces:** Consumes 任务 1 生成 CSS／reference；Produces 唯一全局基础入口、官方字体 family、`checkDesignSystem` 的 `foundations` 检查；保留 `ThemeProvider` 原签名和 `attribute="class"`。

- [x] **1. 写失败用例。** 现有 typography／layout 测试改为验证 Atlassian Sans／Mono、无旧字体／无变量自引用、Provider 拓扑不变。新 checker 测试 `rejects_missing_foundation_topic_or_token_anchor`、`rejects_missing_generated_css_import`。E2E 验证真实字体请求同源、阻断第三方字体网络请求后仍使用本地字体、Light／Dark／System 切换、中文混排与公式代码可读；保留测试所需自有 loopback 服务，不能用阻断整个页面加载的 offline 模式伪测字体。不要仅断言 CSS 字符串中出现 family。
- [x] **2. 跑 focused RED。** `pnpm exec jest --runInBand --runTestsByPath src/app/__tests__/typography-css.test.ts src/app/__tests__/layout.test.tsx src/components/__tests__/theme-provider.test.tsx` 和 `node --test scripts/__tests__/check-design-system.test.mjs`。
- [x] **3. 实现基础入口。** `globals.css` import 生成 CSS 和字体，保留 Tailwind／shadcn 入口，消除自维护值及颜色混算对官方值的替代。既有 `background/foreground/card/popover/primary/secondary/muted/accent/destructive/border/input/ring/sidebar/chart` 只做语义桥接，记录每个桥接来源；补足选中、hover／pressed、焦点及状态独立语义。半透明值在实际表面合成后验证。字体从有许可的官方资产落地，移除两项 Google font import，保留真实产品名称和 Provider 结构；不调用 `setGlobalTheme` 建第二主题 owner。
- [x] **4. 完成全部 Foundations。** 按官网及公开子指南逐项交付 Tokens、Accessibility、Content、Spacing、Grid、Color、Typography、Motion、Iconography、Illustrations、Logos、Elevation、Border、Radius。基础 CSS／工具类实际提供适用的文字、间距、表面、边框、圆角、动效及 reduced-motion 能力；布局原则不变成无意义 wrapper。Lucide 与真实品牌资产按适配记录处理，中文 fallback 根据官方栈和 Windows 实际字形验证。字体许可无法核实时报告具体缺口，不暗换方案。
- [x] **5. 验证第一步。** 跑上述 GREEN、`pnpm run check:design-system -- --phase foundations`、`pnpm exec playwright test tests/e2e/typography.spec.ts` 和下文阶段门禁。字体／CSS 基础须在现有页面和静态导出中可用；状态为“基础可用”，业务未迁移如实记录。

**第一步完成条件：** 基础全文＋全量逐项说明齐全，来源／生成／检查离线可重现，真实字体／主题／基础代码已工作。核心缺口不得推给第二／三步。

## 第二步：Components 文档与完整基础组件代码

### 第二步覆盖分配

以下是本地实现映射决定；源码文件不必与 ADS 导出一一同名。catalog 要把覆盖附件的 C／子入口／MCP 记录逐项连接到负责任务，追加公开新条目时不得遗漏。

| 任务               | 现有 UI owner                                                                                                                                                                                                 | 缺失适用基础源码／映射                                                                                                                                                                                                    |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 3 动作与选择       | `button.tsx`、`toggle.tsx`、`toggle-group.tsx`、`checkbox.tsx`、`switch.tsx`                                                                                                                                  | `button-group.tsx`、`radio-group.tsx`、`slider.tsx`；SplitButton 由 ButtonGroup＋Button＋DropdownMenu 公开组合，FilterButton 用已有选择原语及公共变体                                                                     |
| 4 输入与日期       | `input.tsx`、`textarea.tsx`、`input-group.tsx`、`field.tsx`、`label.tsx`、`select.tsx`、`command.tsx`                                                                                                         | `calendar.tsx`、`date-picker.tsx`、`combobox.tsx`；日期／时间输入是受控基础能力，不增加业务表单                                                                                                                           |
| 5 内容与对象       | `avatar.tsx`、`badge.tsx`、`card.tsx`、`item.tsx`、`empty.tsx`、`separator.tsx`                                                                                                                               | `aspect-ratio.tsx`；AvatarGroup／Tag／Lozenge／DateLabel 用对应 owner 的公开导出／变体，Comment、Image／Object／Logo／Tile 用实际基础组合，不新增协作工作流                                                               |
| 6 导航与浮层       | `breadcrumb.tsx`、`sidebar.tsx`、`sheet.tsx`、`resizable.tsx`、`scroll-area.tsx`、`collapsible.tsx`、`dropdown-menu.tsx`、`popover.tsx`、`tooltip.tsx`、`dialog.tsx`、`alert-dialog.tsx`、`overlay-layer.tsx` | `tabs.tsx`、`pagination.tsx`、`navigation-menu.tsx`、`spotlight.tsx`；Link 为真实 anchor＋公共外观，Drawer／Panel／Blanket／Popup 映射实际 Sheet／Dialog／Popover owner                                                   |
| 7 数据与过程       | `table.tsx`、`progress.tsx`、`skeleton.tsx`、`spinner.tsx`                                                                                                                                                    | `data-table.tsx`、`table-tree.tsx`、`inline-edit.tsx`、`progress-indicator.tsx`、`progress-tracker.tsx`；仅通用受控呈现，不取数、不写业务状态                                                                             |
| 8 消息             | `alert.tsx`、`toast.tsx`                                                                                                                                                                                      | Banner／InlineMessage／SectionMessage 对应 Alert 变体与公开部位；Flag 对应 Base UI Toast，不创建第二通知调度器                                                                                                            |
| 1／2／9 基础及其他 | 官方 token／CSS、Tailwind 布局与 `sr-only`、Base UI 语义及 Portal                                                                                                                                             | Box／Inline／Stack／Flex／Grid／Bleed／Responsive／Text／MetricText／Heading／Code／Pressable／Anchor／Focusable／VisuallyHidden 逐项说明真实基础代码映射并验证，不为它们强造 wrapper；库／工具／弃用／受限项登记采用边界 |

每个第二步任务先将对应 ADS 指南／示例／版本和 registry 源记录进 `design-system/source.json`，再修改样式；任务 9 对账不能替代前置溯源。新源码优先由当前 shadcn Base UI 对应 registry 取得；CLI 固定当次已核对版本，先 `view`／`--dry-run` 查差异，不能覆盖已有文件。没有直接 registry 项的通用组合只在上表职责文件内实现，使用已有 primitives 的类型和公开行为，按对应 ADS 用法验证。新依赖仅限官方组件实际需要的依赖，修改 `package.json`／lockfile 时记录来源和范围；不借此升级整个栈。新发现的同职责条目归入相应任务，不能全部记“未来实现”而宣布第二步结束。

### Task 3：动作、图标按钮与选择控件

**Files:** 第二步表任务 3 的 UI 文件；Create `src/components/ui/__tests__/actions.test.tsx`；Create／更新 `docs/design-system-components.md`、`design-system/components.catalog.json`。

**Interfaces:** Consumes 第一层 CSS tokens；Produces 真实 `Button`／`buttonVariants`、Checkbox／Switch／Toggle 等上游签名和新官方源导出。`variant`／`size` 语义映射写入组件文档，既有调用在此步保持可运行；第三步统一迁移并清除不必要旧用法。

- [x] **1. 写失败测试并 RED。** `actions.test.tsx` 的 `selected_and_focus_are_independent`、`mixed_checkbox_exposes_state`、`icon_button_has_name_and_stable_hit_area`、`disabled_does_not_submit`、`split_action_and_menu_do_not_both_fire`。断言真实 ARIA／事件及适用状态；普通、primary、subtle、danger 等外观只按对应官方版本出现的语义定义，不自造随机变体。Run `pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/actions.test.tsx`。
- [x] **2. 核对 ADS 对应 Usage、上游源与现有调用。** 为每个适用尺寸、图标布局、selected／hover／pressed／focus／loading 标注实际 token；记录来源中的 feature flag，不把实验 neutral selected 当默认。
- [x] **3. 在拥有样式的 UI 文件实现。** 不用页面 class 覆盖补皮肤，不重写 Base UI Button／Checkbox／Radio 键盘。组件接口沿用官方 props 派生，SplitButton 复用动作与菜单 owner，不产生第三套点击状态。
- [x] **4. 同步文档／catalog 并 GREEN。** 同命令通过，补齐浅深主题与中文例子、缺失的图标按钮文字规范；任务 9 在真实 CSS 下复核焦点／命中区／颜色。

### Task 4：输入、字段、选择器与日期时间

**Files:** 第二步表任务 4；Create `src/components/ui/__tests__/form-controls.test.tsx`；Update 组件文档／catalog、必要 registry 依赖。

**Interfaces:** Consumes 第一层基础及任务 3 动作；Produces 官方 Input／Field／Select／Calendar／Combobox 等源 API。基础组件只接值与事件，业务何时保存不由它决定。

- [x] **1. 写失败用例并 RED。** `field_label_error_and_help_are_associated`、`readonly_and_disabled_are_distinct`、`mixed_chinese_input_keeps_composition_events`、`select_in_dialog_retains_portal_and_focus`、`calendar_keyboard_and_unavailable_date`、`combobox_empty_and_invalid_value`。Run `pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/form-controls.test.tsx`。
- [x] **2. 从官方源生成缺失控件并应用基础。** 所有边框、背景、字号、间距、图标和状态从第一层取得；日期格式／不可选条件通过公开参数传入，不写业务默认时区或额外限制。InputGroup 使用官方子部件。
- [x] **3. 完成文档／catalog 与 GREEN。** 标签、必填说明、帮助／错误位置、受控／非受控和长文本例子与源码一致。刷新草稿恢复由第三步实际业务字段 owner 承接，不把基础输入框做成通用持久化服务。

### Task 5：表面、文字、对象、徽标与空态

**Files:** 第二步表任务 5；Create `src/components/ui/__tests__/content-primitives.test.tsx`；Update 组件文档／catalog。

**Interfaces:** Consumes 第一层文字／表面 tokens；Produces Card／Item／Avatar／Badge／Empty 等实际导出和公共语义变体，基础颜色不根据业务名称猜测。

- [x] **1. 写失败用例并 RED。** `draggable_surface_and_menu_are_distinct_targets`、`status_count_and_tag_have_distinct_semantics`、`missing_avatar_or_image_has_accessible_fallback`、`long_title_does_not_hide_actions`、`empty_error_and_no_match_are_distinct`。Run `pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/content-primitives.test.tsx`。
- [x] **2. 实现公共样式和必要导出。** 可拖动／raised 与普通静态表面分开；对象／标签／状态变体不共用一个随意的 muted 外观。Heading／Text／Metric／Code 使用第一层角色，HTML 语义与字体大小分开；保留真实图像颜色与品牌身份。
- [x] **3. 补齐组合状态样例、文档和 GREEN。** AvatarGroup、Comment 等通用组合实际由真实基础组件构成；无真实作者／协作功能不创建产品入口。Task 9 验证颜色、对齐、长中文和更多菜单可辨认。

### Task 6：导航、容器、浮层与焦点

**Files:** 第二步表任务 6；Create `src/components/ui/__tests__/navigation-overlays.test.tsx`；Update 组件文档／catalog。

**Interfaces:** Consumes 基础层级／tokens 与任务 3；Produces 现有 `useOverlayMenuLayer(): string` 及 Base UI Portal／Dialog 等公开接口；不改 Sidebar 的业务导航数据。

- [x] **1. 写失败用例并 RED。** `dialog_menu_portal_respects_layer_and_returns_focus`、`escape_or_backdrop_is_never_approval`、`tabs_keyboard_and_active_state`、`pagination_is_navigation`、`tooltip_has_no_interactive_content`、`sheet_and_scroll_area_keep_keyboard_access`。Run `pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/navigation-overlays.test.tsx`；保留现有 `catalog-feedback.test.tsx` 的有效回归，按新规范修正过时实现断言。
- [x] **2. 实现样式及缺失基础。** 使用统一 layering 引用，不每个页面增加手写 z-index；保留 `overlay-layer.tsx` 已有 Portal context owner，通过公开 Base UI 能力工作，不禁用 focus trap。Spotlight 是可复用基础提示，不创建自动 onboarding 工作流；ADS Caution／弃用包不安装。
- [x] **3. 文档／catalog 和 GREEN。** 一次一个 modal，正确的标题／关闭／焦点返回，Menu／Select／Tooltip 区别明确；导航样式不改变布局 A。真实浮层叠放与窗口缩放在任务 9／15 验证。

### Task 7：数据表、层级、行内编辑与过程显示

**Files:** 第二步表任务 7；Create `src/components/ui/__tests__/data-process.test.tsx`；Update 组件文档／catalog 及官方数据表实际所需依赖。

**Interfaces:** Consumes Table／Collapsible／Input／Button 等现有公共 props；Produces 可复用受控表格／层级／编辑／步骤组件及其从实现导出的 TS 类型，不复制 API／业务 DTO。组件接 `data`／受控选择或展开值与回调；不会请求 API 或自动保存业务实体。

- [x] **1. 写失败用例并 RED。** `table_selection_and_sort_callbacks_are_controlled`、`tree_disclosure_preserves_row_identity`、`inline_edit_cancel_keeps_original_value`、`inline_edit_does_not_save_on_unrequested_blur`、`progress_distinguishes_indeterminate_and_confirmed`。Run `pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/data-process.test.tsx`。
- [x] **2. 按官方源／组合补齐实现。** 缺少 registry 直接项时使用 Table／Collapsible／公开 primitives 的组合，并写明类型；排序／分页／跨页选择由传入值决定，不内置工程精度、API 限制或假进度。不将普通 disclosure table 冒称完整 treegrid 键盘实现。
- [x] **3. 完成状态、文档与 GREEN。** 步骤状态、loading、空、错误、不可编辑和长文本均可表达；暂未接业务也有真实可调用代码和验证，不能留空壳到第三步。

### Task 8：消息与 Flag／Toast 反馈机制

**Files:** `src/components/ui/alert.tsx`、`toast.tsx`、`src/components/ui/__tests__/catalog-feedback.test.tsx`；Create `src/components/ui/__tests__/feedback.test.tsx`；Update 组件文档／catalog。

**Interfaces:** Consumes 基础状态色、动作及浮层能力；Preserves `toast`、`createToastManager`、`Toaster`、Toast 子部件与官方 Base UI manager 的增／改／关接口，不创建第二份通知状态。采用 default／bold／auto-dismiss 时使用公开 props 和当前 manager 支持的元数据记录，类型从官方 props 派生。

- [x] **1. 写失败计时／组合测试并 RED。** `info_success_auto_dismiss_after_8000ms`、`warning_error_and_loading_do_not_auto_dismiss`、`hover_or_focus_clears_timer_and_leave_restarts_full_8000ms`、`background_stack_item_does_not_expire_early`、`same_operation_id_updates_without_duplicate`、`toast_remains_accessible_with_modal`、`warning_is_not_error_palette`。Run `pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/feedback.test.tsx src/components/ui/__tests__/catalog-feedback.test.tsx`。
- [x] **2. 核对 Spec 第 9 节和冻结官方行为路径。** 8 秒仅属于自动消失变体；info／success 按内容决定，warning／error 不自动消失。default／bold 的可关闭和过期规则分别处理；暂停后重启完整时长。组可访问名称、最多两个动作、分组顺序按官方指南；固定 `limit=5` 和按索引隐藏第 4／5 项等当前自定规则不能直接继承为标准。
- [x] **3. 在原 Toast owner 实现并 GREEN。** 可访问行为通过 Base UI 生命周期与公开扩展点完成，必要的 ADS 变体计时也只在此 owner 协调；若公开能力确实冲突，报告具体证据，不能改成禁用 trap 或自建通知系统。中上方宿主按应用视区定位；第三步统一业务宿主接入和真实成功确认。
- [x] **4. 同步文档。** Alert 变体覆盖 Banner／InlineMessage／SectionMessage；反馈类型、关闭、动作、屏幕阅读和错误恢复说明与实际源码一致。

### Task 9：全目录对账与真实组件状态验证，验收第二步

**Files:** `design-system/components.catalog.json`、`scripts/check-design-system.mjs`／tests、`docs/design-system-components.md`；Create `tests/e2e/fixtures/{design-system-cases.tsx,design-system.ts}`、`tests/e2e/design-system.spec.ts`；必要时更新 `playwright.config.ts` 和 `playwright.browser.config.ts` 的测试匹配，不改 fixture 端口／串行隔离语义。

**Interfaces:** `design-system-cases.tsx` 仅导出 `mountCase(container: HTMLElement, caseId: string): () => void`，用真实 UI 源码挂载并返回卸载函数；caseId 与 catalog 的验证记录关联。`design-system.ts` 复用仓库现有 `next/dist/compiled/webpack` 和 `tests/native/typescript-loader.cjs`，只在 Playwright worker 的自有临时目录打包，再向已经打开的真实应用页面加载，测试后清理。不增生产路由、独立服务器、Tauri IPC 或产品 runtime。

- [x] **1. 写 checker 失败测试。** `every_current_ui_owner_has_catalog_entry`、`every_public_entry_has_documented_destination`、`unused_applicable_ui_requires_implementation_and_verification`、`examples_import_real_exports`。删去一条 C／子导航／MCP 对应记录及一个 ui owner，均应报具体缺口；非 UI 工具允许有理由的适用性记录，不要求造组件。
- [x] **2. 补齐全目录去向。** 逐页核对公开 Usage／Examples／Code／a11y／Changelog，完成每个基础控件的真实调用／部位／变体／token／主题／状态／误用／阶段；Rovo／AMP、工具、Deprecated／Restricted 等记录评估和替代，不把它们混作新的基础控件数。
- [x] **3. 为真实状态用例写浏览器检查。** 对适用状态覆盖 Light／Dark、长中文、窄窗、键盘、reduced-motion、缩放、focus＋selected、Portal 及合成后对比。按 Spec 的适用条件验证普通文字 4.5:1、大字与必要非文字 UI 3:1，文字缩放 200%、reflow 等效 400%／320 CSS px；二维内容仅按标准必要性例外，焦点不能被作者内容完全隐藏，不把 disabled 例外套成所有对象阈值。所有测试用例都 import 产品 UI 文件，CSS 来自当前应用生成入口；测试外层只用简单布局样式，组件视觉来自实际源码，不加一套模拟皮肤。例子只存在于测试，不交付可浏览预览。
- [x] **4. GREEN。** `node --test scripts/__tests__/check-design-system.test.mjs`、`pnpm run check:design-system -- --phase components`、`pnpm exec jest --runInBand src/components/ui`、`pnpm exec playwright test tests/e2e/design-system.spec.ts` 通过，再执行阶段门禁。组件值／样式在真实 CSS 下验证，不能只看 jsdom ARIA 就称视觉通过。

**第二步完成条件：** 36 个现有源码 owner 全部有去向，所有适用缺失基础组件已补齐；全部公共变体和状态实际消费第一层基础，目录／文档／源码／样例可互相追溯。未用于业务的适用组件登记“已实现但未接通”，不允许以未来使用为由延期其实现。

## 第三步：项目采用文档与现有全前端接入

### Task 10：全局壳层、导航与项目／会话组合接入

**Files:** `src/app/layout.tsx`、`src/app/(chat)/{layout.tsx,(conversation)/layout.tsx,@sidepanel/layout.tsx,@sidepanel/page.tsx}`、`src/app/(knowledge)/layout.tsx`、`src/app/plugins/layout.tsx`；`src/components/{app-sidebar.tsx,app-title-bar.tsx,mode-toggle.tsx}`、`src/components/chat/{chat-header.tsx,workspace-*.tsx,create-workspace-dialog.tsx,full-access-warning-dialog.tsx,permission-profile-selector.tsx}`；相关就近 tests。Create `design-system/adoption.json`，开始重写 `docs/design-system.md`。

**Interfaces:** Consumes 已完成的 Foundations／UI；Preserves 现有路由、Workspace／Thread hooks、窗口 adapter 与权限 contract；Produces 壳层及导航实际采用记录。

- [x] **1. 补失败回归并 focused RED。** 扩展 app-sidebar／title-bar／workspace-group-header tests：跨路由选中准确、长项目名不挤掉菜单、项目隐藏不停止运行；E2E 选中＋键盘焦点及主题切换中上方反馈不漂移。Run `pnpm exec jest --runInBand src/components/__tests__/app-sidebar.test.tsx src/components/__tests__/app-title-bar.test.tsx src/components/chat/__tests__/workspace-group-header.test.tsx`。
- [x] **2. 迁移壳层相关调用。** 用公共变体替代硬编码皮肤，保留单侧栏／右侧栏／原生标题栏职责和布局；不新增设置路由、顶部导航或第二 runtime。基于实际目录补全 adoption 记录，表中 glob 是枚举范围，不是遗漏新文件的许可。
- [x] **3. 同步项目采用章节并 GREEN。** 记录路由、页头／对象／批量操作层级、窗口／缩放与实例；将同一反馈 manager 的宿主统一在适用应用内容层，移除多重 provider 造成的重复显示，但不改变操作权威 owner。

### Task 11：知识库真实页面与全部弹窗接入

**Files:** `src/components/knowledge/{knowledge-page.tsx,catalog/*.tsx,detail/*.tsx,ingestion/*.tsx,reader/*.tsx,shared/*.tsx}`、相关 `__tests__`；`tests/e2e/{knowledge-management,knowledge-ingestion,knowledge-reader,knowledge-subagent}.spec.ts`；`design-system/adoption.json`、项目采用文档。

**Interfaces:** Consumes 基础／UI 和现有 KnowledgeClient／hooks；Preserves 服务器状态、真实卡片／表格／阅读器组成、双栏滚动、分块与原文关系、数据传输说明和原生选择边界。

- [x] **1. 补关键回归并 RED。** 卡片打开／拖柄／更多菜单各自独立；一行或长标题仍能找到更多按钮；处理、失败、空、无匹配、禁用分别呈现；编辑中异常不丢输入，不将关闭当保存。Run `pnpm exec jest --runInBand src/components/knowledge`。
- [x] **2. 全量迁移相关调用。** 清理自制状态色／font／边框／圆角／按钮尺寸覆盖，选择已实现公共变体，保留内容、操作分组和 reader 双栏；没有 bbox 等状态不伪造来源或定位。适用普通表单的刷新输入保护在其现有字段 owner 实现，只保存允许的非敏感草稿；不新增通用业务草稿服务，不持久化原始路径／credential。
- [x] **3. 同步采用记录与 GREEN。** `pnpm run test:e2e:knowledge -- tests/e2e/knowledge-management.spec.ts tests/e2e/knowledge-ingestion.spec.ts tests/e2e/knowledge-reader.spec.ts`；检查真实 CSS 和全体弹窗状态，fixture 不外推 MinerU／Qdrant／真实文件选择已验证。

### Task 12：插件、技能、详情与配置接入

**Files:** `src/app/plugins/{page.tsx,skills/page.tsx}`；`src/components/plugins/{catalog-*.tsx,plugins/*.tsx,skills/*.tsx}` 的呈现 owner、就近 tests；`tests/e2e/{plugin-management,skill-catalog}.spec.ts`；adoption 与项目采用文档。

**Interfaces:** Consumes 公共 UI 与现有 plugin runtime／catalog；Preserves Host／Agent attachment／安装／信任／软件连接独立状态及真实品牌图标，不改 provider、包或签名 contract。

- [x] **1. 补失败用例并 RED。** 验证插件目录／详情在内容区居中、搜索／tabs／筛选分组保留；安装 pending 不报成功、失败有安全下一步、停用与未就绪分开、配置 modal 内 Select 可达。Run `pnpm exec jest --runInBand src/components/plugins`。
- [x] **2. 迁移目录、全部详情及技能弹窗。** 公共卡片／按钮／徽标／表面统一采用；保留 RFEM／Rhino 等真实资产，不移动状态到纯样式组件。反馈关联稳定操作 ID，重复点击与迟到结果不能写错对象；成功等待实际 owner 回执。
- [x] **3. GREEN 与记录。** `pnpm run test:e2e:browser -- tests/e2e/plugin-management.spec.ts tests/e2e/skill-catalog.spec.ts`；真实原生安装／picker／信任采用既有 checklist 另验，浏览器 fixture 不证明实际软件连接。

### Task 13：assistant-ui 适度视觉映射与全部聊天呈现接入

**Files:** `src/components/assistant-ui/elements/*.tsx` 的实际样式 owner、`src/components/chat/*.tsx` 的呈现 owner、`src/components/MyAssistant.tsx` 的样式组合（仅确需时）；相关 `__tests__`、`tests/e2e/{chat,composer-send-state,composer-references,attachments,tool-activity,subagent-sidebar,approval-presentation}.spec.ts`；adoption 与项目采用文档。

**Interfaces:** Consumes 第一层视觉与实际复用的第二层普通 UI；Preserves 当前 assistant-ui 公共组合、所有 Runtime／状态／滚动／审批接口，不新建消息 adapter 或聊天组件体系。

- [x] **1. 先锁定行为回归。** 复用真实官方 Runtime 测试，覆盖流式工具混排、推理默认折叠、发送／停止与 IME、引用菜单／附件、长历史滚动、只读子会话、审批失效／失败／恢复和草稿保留。Run `pnpm exec jest --runInBand src/components/assistant-ui src/components/chat src/components/__tests__/MyAssistant.test.tsx`；本轮样式任务不能以改断言为由更改这些既有行为。
- [x] **2. 只在公开样式入口映射。** 文字／表面／边框／适用状态色／圆角等引用共享基础；间距与字重逐项检查换行和命中区。移除聊天独立色板，不复制 Rovo 工具卡、重排消息或换滚动机制；缺乏无侵入映射则登记例外。
- [x] **3. 同步记录并 GREEN。** 标准 E2E 执行 chat／composer／attachments，browser-mode 执行 tool-activity／approval，knowledge fixture 执行 subagent-sidebar；按现有配置分别运行，不合并不同共享 fixture 进程。真实 IME、剪贴板与缩放在任务 15 原生验收。

### Task 14：全前端漏项审计、采用文档与长期治理闭环

**Files:** `design-system/adoption.json`、`scripts/check-design-system.mjs`／tests、`docs/design-system.md`；按实际审计补全 `src/app`／`src/components` 其余呈现文件；Desktop `docs/{README,frontend-engineering,architecture}.md`、适用 AGENTS、仓库 `docs/{README,status,CHANGELOG}.md` 的必要事实／引用。

**Interfaces:** Consumes 前三步全部来源／catalog／采用记录；Produces `check:design-system -- --phase adoption` 的全量覆盖结果及第三份规范。不存在的功能不产生新入口；不为“所有代码接入”修改无关逻辑。

- [x] **1. 写 checker RED。** `rejects_unreviewed_frontend_file_or_route`、`rejects_legacy_font_and_unregistered_visual_override`、`allows_explained_engineering_content_exception`、`rejects_missing_component_export_or_doc_anchor`。以 TypeScript AST／CSS 解析按真实 import、调用和样式审计，不用会把工程颜色、PDF／图纸资源等一律误报的简单数字禁令；例外有原因、来源和退出条件。
- [x] **2. 审计全部前端范围并修复缺口。** `src/app/**/*.{tsx,css}`、`src/components/**/*.{tsx,css}`、其他实际产生视觉的 `src` 文件、相关 route／全局样式都登记；纯运行／数据文件注明为何无需视觉修改，不凭本计划列举的页面推断没有其他调用。清除重复皮肤、过期变体和恢复旧字体的测试／fixture；保留必要布局与有依据例外。
- [x] **3. 完成第三份规范。** 实际采用的基础／组件、各页面组合／默认变体、反馈／表单／浮层采用、assistant-ui 边界、例外／缺口／验证、未来功能准入完整。基础和组件规则只引用前两份，不重抄值。所有已交付官方目录记录可双向导航，实验／受限／工具评估不冒充能力。
- [x] **4. 同步长期引用并 GREEN。** 将旧规范冲突和 `@artifact` 过时说明按实际 `@sidepanel` 修正，保留应用品牌与 state owner；`status` 只填实际验收层级，Changelog 不写执行流水账。Run `pnpm run check:design-system -- --phase adoption`、两个 Node script tests 以及文档门禁。

### Task 15：最终自动化与 Windows 原生验收

**Files:** 已有 E2E／原生 checklist 与三份长期设计文档的实际验证状态；只按发现的新问题修改相应 owner，不再另造 UI。

**Interfaces:** Consumes 第一、二步已验收资产及第三步全量采用；Produces 自动／浏览器／原生分别可追溯的证据和明确缺口，不改变产品 contract。

- [x] **1. 执行最终全量自动门禁。** 使用下文顺序；检查 TypeScript、Jest、lint、format、静态 export、标准及 browser-mode E2E、knowledge fixture 和派生产物。既有失败必须和本次变化归因分开，未执行或失败的门禁不得写通过。实际结果见下方执行记录；标准 E2E 首轮失败后定向复验，不记为整套一次通过。
- [x] **2. 真实浏览器检查生产页面。** 保留入口 URL／title／console、真实内容和目标交互证据，验证浅深／系统主题、宽／窄窗口、长中文、数据稠密、无数据／无匹配／读取失败、缩放／键盘／减少动态效果、more 菜单与图标按钮可辨认。测试 screenshots 是实现验收，不复刻预览当基准。
- [x] **3. Windows Tauri 实际页面验收。** 用当前产品验证标题栏／窗口控制、中文 IME、剪贴板、焦点／浮层、菜单、native picker、现有 plugin 信任／安装等适用真实流程；不写入工程模型。`node scripts/native-agent-http.mjs --ui --dataset dense` 可补充实际 assistant 代码的 synthetic 证据，但不代替真实壳层／数据。未经执行的在线 Provider／工程软件行为不作主张。
- [x] **4. 按结果同步三份文档与清单。** 记录真实执行的命令／退出码／限制和各项状态；适用基础／组件缺口或前端未接入项未解决时不标整个计划完成，回到实际 owner 修复后仅重复受影响检查。

**2026-11-04 执行记录：** 任务 1～14 的基础、组件和现有前端采用已落地；Node 检查 28 项、Jest 138 套件／915 项、TypeScript、lint（0 error／4 条既有 warning）、正常与 registry 补充格式、生成与 adoption、生产静态构建、文档及 diff 检查通过。真实 Chrome 共享组件 26／26、browser-mode 56 通过／1 配置跳过、知识专用 fixture 22／22；标准 E2E 首轮 101 通过／19 失败／3 跳过，修正旧视觉／选择器／夹具及发现的组件问题后，相关用例定向复验通过，没有将首轮改写为整套成功。最后字体层叠修复后另验页面相关用例 17／17。代码图已更新。

首次验收时，任务 15 的第 2、3 项保留未勾选：已执行 Chrome 生产组件和实际 Windows Tauri 部分页面检查，但 fixture 不等于全部真实生产数据验收。实机 API readiness 超时、Agent 未就绪；中文 IME 候选、系统剪贴板、实时聊天和真实安装／信任等联合验收未完成。原生已验证窗口、主题、插件目录／详情／技能弹窗、Unicode 搜索及未导入的 picker 状态；不能据此标整个计划完成。详细状态见三份设计文档与原生 checklist。当前分支 `005-desktop-agent-product`；未创建分支、stage、commit 或 push，未修改 backend／Rust source。

## 每步验证、完成与提交约束

执行路径以 Windows PowerShell 为准。focused RED／GREEN 在各任务执行；下面全量命令在每个阶段结束执行一次，只有新变化／失败才重复。各项产生的既有生成文件变化（如 `next-env.d.ts`）先检查归属与 diff，不盲目恢复或顺带提交。

在 `apps/desktop`：

```powershell
node --test scripts/__tests__/generate-design-system.test.mjs scripts/__tests__/check-design-system.test.mjs
pnpm run generate:design-system -- --check
pnpm run check:design-system -- --phase foundations  # 第一步
# 第二步改为 components，第三步改为 adoption；后者包含前序检查
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
pnpm run test:e2e:knowledge
```

在仓库根目录，每步包含文档／代码变更后：

```powershell
graphify update .
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- <本任务实际修改路径>
git status --short
```

- [x] 每个任务检查自身增量 diff 与相关检查结果，逐项更新复选框；不能 stage 用户原有修改以凑任务提交。
- [x] 按用户后续要求，全部任务通过后在当前分支统一提交并推送；不创建分支，不拆分阶段提交。使用精确任务清单 stage 并检查 staged diff；不纳入无关改动、测试缓存、凭据和临时验收资源。
- [x] 第一、二步即同步更正受影响长期说明／入口；尚未交付的文档用待交付文字而非失效链接，不把项目采用主文提前写成已迁移。
- [x] 三步状态明确为“基础可用”“组件可用”“现有前端已接入”的证据描述，产品成熟度仍使用仓库已有四类；目录数量、文件存在或一个漂亮截图均不独立构成完成。

## Spec 覆盖与计划自检

| Spec                                            | 负责任务／验收                                                 |
| ----------------------------------------------- | -------------------------------------------------------------- |
| 1／1.1～1.4：三步、共享修改、保留布局和真实功能 | 全局约束、任务 1～15、三处阶段完成条件                         |
| 2／3：官方依据、完整目录、来源与状态            | 任务 1、2、9、14；source／catalog／adoption 分别负责，不拼数量 |
| 4：真实导航与页面模板                           | 任务 10～14；按真实 `@sidepanel`，不新增入口                   |
| 5／6／12.1：全量 tokens、字体、基础可用说明     | 任务 1／2，包含独立代码、完整中文逐项说明和离线重现            |
| 7／7.1／7.2：基础组件源码、变体、状态和模板     | 任务 3～9，含未用于业务的适用控件，不留到第三步                |
| 8／9／11／16：交互、反馈、可访问性／中文        | 任务 2～9 固定基础能力，任务 10～13 采用，任务 15 原生复核     |
| 10：assistant-ui／Rovo／工程边界                | 任务 9 适用性记录、任务 13 视觉映射、任务 15 证明边界          |
| 12：现有栈和 owner                              | 全局约束、文件接口地图、各任务 Interfaces                      |
| 13／14／17：三份文档与长期维护                  | 对应三步同步维护，任务 14 最终闭环；无第四套人工规范           |
| 15：验证与完成标准                              | 每项 RED／GREEN、每步全量门禁、任务 15；未验证不标完成         |
| 18／19：审阅、适配和证据                        | 本计划已获后续执行授权；不据废弃预览改产品                     |

自检要求：各下游使用上文已定义的文件／接口；每个 Review Focus 有实际测试任务；新控件来自官方源或明确的公共组合；无基础／组件延期到第三步的条款；无新设计系统平台、业务 runtime 或工程执行；永久规则只进入三份指定文档及各自工程事实源。

续验（2026-11-04）：已定位为 Docker／PostgreSQL 未启动，恢复原有 PostgreSQL 和 Qdrant 容器后 API／Agent ready，另一次真实冷启动自动 ready。搜索框与 assistant-ui 真实拼音候选、composition、系统剪切／粘贴通过；现有测试项目完成一条禁止工具和文件操作的真实模型文本消息。已同步原生清单和项目规范。新安装／信任、审批恢复和工程事务仍未验收，不把部分通过改为任务 15 全部完成。未修改 backend／Rust 或超时阈值，未提交。


最终续验（2026-11-04，后续记录取代前述未完成状态）：用户明确批准隔离 RFEM 0.1.3 签名安装／静态技能信任与日常库 0011 升级，两项均已执行。原生安装保持停用、无 Key，正常重启状态一致；原生新官方 ApprovalCard 完成三种决定、刷新恢复、重复激活单提交及一次执行后拒绝余项，精确合成文件字节为 0／9／18。官方 Computer Use 窄窗、Tauri WebView 100%／125%／150% zoom、CDP 系统主题媒体与减少动态复核通过；CDP 模拟不冒充 Windows 全局设置。日常默认 identifier 新代码冷启动 API／Agent 自动 ready，既有两个知识库及 372 分块文档可读，菜单 Escape 恢复原 trigger 焦点。任务 15 第 2、3 项据此关闭。

原生验收发现的 lease 身份、checkpoint 上下文与封存草稿来源问题已在真实 owner 修复并审查，增加 0011 可空 stage lease 外键，未猜测回填历史；API 最终 full 为 680 通过／16 跳过。审批页面仅官方 Card 与三个真实决定，未引入全屏 modal／结束／稍后／额外批量提交按钮。当前整进程重启缺失冻结 scope 仍拒绝恢复，这是现有 contract，页面刷新成功不外推为任意进程续跑。所有一次性安装及审批 DB／路径已按精确 owner 清理，日常包、凭据和业务数据未变。Agent 与桌面最终全量回归正在收尾，结果与提交在全部完成后另行记录；不将运行中或历史失败命令写为通过。


最终完整回归（2026-11-04）：Agent `uv run python -m pytest -q` 为 **1314 passed / 65 skipped / 2 warnings**，零失败；API full **680 passed / 16 skipped**；Desktop Jest **138 suites / 907 tests**；最终标准 Playwright **127 passed / 2 configured live skips**、browser-mode **58 passed**、知识库专用 fixture **22 passed**。Node 来源／生成 **29 passed**，真实共享组件模块 **28 passed**。TypeScript、lint（0 error／4 条既有 warning）、正常格式与被默认 ignore 的 registry／globals CSS 显式格式检查、生成漂移和 adoption 检查通过；最终 static export 成功，保留原有路由。中间失败的环境、测试契约与样式问题均已定位，保留历史失败记录，不倒改为成功。

Windows 测试服务器端口修复仅涉及测试 helper／测试：排除当前 dynamic／excluded ranges，独占 bind／listen 探测；未添加 child startup retry、未放宽 timeout、未改 OS 设置或生产启动逻辑。原 49959 历史占用者无法追溯，不宣称确定命中 excluded range。相关 focused **51 passed**，最终完整 Agent suite 复跑证明冻结版本通过。官方 Card 完成／拒绝回执颜色另经 Chrome 浅深 RED→GREEN 验证，只修收窄外部 CSS 选择器，未修改官方 Card。
