# ADS 逐项覆盖与采用登记（Spec 附件）

创建：2026-11-03。最近修订：2026-11-04。状态：**已确认设计基线及三步顺序的最终整体审阅附件；当前不生成 plan、不实施**。此前预览作废，业务组成形式保留；后续授权范围内可重做 UI 共享基础样式，不从预览迁入产品。与 [主 Spec](2026-11-03-ads-design-system-design.md) 共同审阅。本附件不改变当前产品能力。

**设计依据保持不变：** ADS Foundations／Components 是基础和组件用法的设计依据；普通组件使用当前 shadcn/ui Base UI 本地源码，AI 区域保持 assistant-ui 机制。每个适用组件记录需补齐 ADS 指南 → shadcn／现有 owner → 本地用法／token／状态样例的映射；本表是目录及来源登记，不能代替主 Spec 第 7.2、12.1、13 节要求的完整长期文档和实际实现。

**三份文档与代码承接规则（已确认）：** 以下全部条目继承此规则，不因移出基础组件样式正文而漏项。第一步完成 `design-system-foundations.md` 的公开 Foundations／子指南与全量 token 说明，同步完成独立可用的基础代码；第二步完成 `design-system-components.md`，同时使用第一步实际基础生成／完善 `src/components/ui` 的全部适用基础控件、样式、变体与状态，包括暂未进入业务的适用基础组件；第三步重写 `design-system.md`，承接页面组合、项目采用、例外及真实接通状态，修改现有全部相关前端代码接入前两步成果。官网非视觉库／工具／弃用或受限条目完整登记适用性与去向，不强行实现成同名 UI 控件。三份文档均直接位于 `apps/desktop/docs`；每一步均同步交付本层文档、代码与验证，时间边界见主 Spec 第 1.4 节。当前只审阅和完善 Spec，不生成 plan，不实施。

## 1. 范围、计数与证据边界

来源为 [官方 Components](https://atlassian.design/components)、[Foundations](https://atlassian.design/foundations)、[Get started](https://atlassian.design/get-started)、[Rovo UI](https://atlassian.design/rovo-ui)、[AMP](https://atlassian.design/amp)、[Tools](https://atlassian.design/tools) 与 [Release phases](https://atlassian.design/release-phases)。以公开导航快照核对目录，不把每页 Examples／Code／Usage／Changelog 分别计成新组件。

- Components 总览去重得到 **91 个入口**，包含组件、primitives、库、工具及弃用项；不是 91 个独立视觉控件。
- 展开上述入口的公开导航并补查 Navigation system／Pragmatic drag and drop，得到 **215 个去重导航入口**，即 91 个总览入口加 124 个子入口。逐项列于第 5～6 节。它是本次可复核快照，不声称包含网站内部、未公开或未来动态新增的所有页面。
- MCP 随包组件元数据另有 **119 个导出记录**，第 7 节逐项列出；它含子组件且与官网导航有版本差异，不拿它替代官网目录，也不与前述数字相加当组件总量。
- 官方 tokens 候选快照有 **623 个去重 CSS 属性名**，包括别名／内部或品牌相关名称；不是 623 个都可直接用于业务的稳定公开 token，详见第 3 节和 [token 名称核对表](2026-11-03-ads-token-inventory.md)。
- 无 badge 不推断 GA；总览卡片与具体导航显示不一致时均保留观察，正式采用前复核具体条目。公开目录未提供完整正文、受限资源或实验功能，不能记为已完全阅读／实现／验证。
- 91／215 是本次公开导航采样计数，119 是当时 MCP 返回记录数，均不是官方永久总量。原导航采样和 MCP 结果未记录可公开复核的完整响应 hash／服务构建版本，保留此证据限制；正式冻结时应重采样并补齐来源标识，不以数量证明官网正文已全部审计。

**全部记录的规范状态为“审阅稿”**，以主 Spec 的已确认决定为约束。**本轮未实施产品；既有产品的 ADS 符合性尚未逐项核验**。下列“当前基础”只陈述已有 shadcn／Base UI／业务组合，不能记为 ADS 已完成；明确缺口列“缺口”。未来条目仍必须具备规范和可复用样例，代码及业务接入分别登记。

## 2. 基础与内容逐项清单

每行采用规则是主 Spec 的细化；依据和适用性按主 Spec 第 2.1、19 节区分。每条记录继承本节明确默认字段：规范状态＝审阅稿；实施核验＝尚未逐项核验（本轮未实施）；产品成熟度未定，后续按仓库四类状态与证据填写。官方阶段单列，文档入口不机械当作可发布组件。现有 CSS、字体和组件不因登记而成为 ADS 实现。

| ID  | 官方主题                                                                                                   | 本项目采用规则                                                           | 官方阶段／依据性质                                 |
| --- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------- |
| F01 | [Foundations](https://atlassian.design/foundations)                                                        | 全系统基础入口；以官方子主题和下列记录对账                               | 文档入口；不推断组件阶段                           |
| F02 | [Tokens](https://atlassian.design/foundations/tokens)                                                      | 语义、主题、迁移与版本；来源单一                                         | 文档入口；不推断组件阶段                           |
| F03 | [All design tokens](https://atlassian.design/components/tokens/all-tokens)                                 | 全量名称与官方用途；不只挑常用颜色                                       | 文档入口；不推断组件阶段                           |
| F04 | [Design tokens explained](https://atlassian.design/foundations/tokens/design-tokens)                       | 角色、层级、强调与状态不可互换                                           | 文档入口；不推断组件阶段                           |
| F05 | [Use tokens in code](https://atlassian.design/foundations/tokens/use-tokens-in-code)                       | 可复现映射到 CSS variables／Tailwind，不复制一套数值                     | 文档入口；不推断组件阶段                           |
| F06 | [Use tokens in design](https://atlassian.design/foundations/tokens/use-tokens-in-design)                   | 设计稿引用同源 token；Figma 资源按实际访问权限                           | 文档入口；不推断组件阶段                           |
| F07 | [Migrate to tokens](https://atlassian.design/foundations/tokens/migrate-to-tokens)                         | 旧值审计、语义归属、迁移与弃用路径                                       | 文档入口；不推断组件阶段                           |
| F08 | [Accessibility](https://atlassian.design/foundations/accessibility)                                        | 语义、键盘、读屏、对比、缩放、重排与减少动效                             | 文档入口；不推断组件阶段                           |
| F09 | [Content](https://atlassian.design/foundations/content)                                                    | 页面、字段、菜单、反馈与 AI 文案统一                                     | 文档入口；不推断组件阶段                           |
| F10 | [Inclusive writing](https://atlassian.design/foundations/content/inclusive-writing)                        | 尊重不同用户，避免归责、歧视和排斥性假设                                 | 文档入口；不推断组件阶段                           |
| F11 | [Language and grammar](https://atlassian.design/foundations/content/language-and-grammar)                  | 简体中文术语、标点和一致性；保留真实工程名词                             | 文档入口；不推断组件阶段                           |
| F12 | [Voice and tone](https://atlassian.design/foundations/content/voice-tone)                                  | 清楚可信，按风险与上下文调整语气                                         | 文档入口；不推断组件阶段                           |
| F13 | [Date and time](https://atlassian.design/foundations/content/date-time)                                    | locale、时区、相对时间可理解，关键记录可查绝对时间                       | 文档入口；不推断组件阶段                           |
| F14 | [Designing messages](https://atlassian.design/foundations/content/designing-messages)                      | 错误、警告、成功、信息与下一步；不编造原因                               | 文档入口；不推断组件阶段                           |
| F15 | [Spacing](https://atlassian.design/foundations/spacing)                                                    | 8px 基准及完整细分尺度；紧凑不等于删减命中区                             | 文档入口；不推断组件阶段                           |
| F16 | [Layout primitives](https://atlassian.design/foundations/spacing/primitives)                               | 布局关系用现有 Tailwind／语义结构承接                                    | 文档入口；不推断组件阶段                           |
| F17 | [Grid](https://atlassian.design/foundations/grid)                                                          | 主要区域对齐与流式布局；保留布局 A                                       | 文档入口；不推断组件阶段                           |
| F18 | [Color](https://atlassian.design/foundations/color)                                                        | 品牌、交互、状态、选择、焦点、分类分别映射                               | 文档入口；不推断组件阶段                           |
| F19 | [Accents](https://atlassian.design/foundations/color/accents)                                              | 分类强调不承担成功／危险语义                                             | 文档入口；不推断组件阶段                           |
| F20 | [Color picker swatches](https://atlassian.design/foundations/color/color-picker-swatches)                  | 未来颜色选择器预留；不新增当前业务功能                                   | 文档入口；不推断组件阶段                           |
| F21 | [Data visualization color](https://atlassian.design/foundations/color/data-visualization-color)            | 图表配色、图例、非颜色区分；未来图表同样遵循                             | 文档入口；不推断组件阶段                           |
| F22 | [Color palette](https://atlassian.design/foundations/color/color-palette)                                  | 原始色板作来源参考，页面消费语义 token                                   | 文档入口；不推断组件阶段                           |
| F23 | [Typography](https://atlassian.design/foundations/typography)                                              | 标题、正文、数字与代码采用官方角色                                       | 文档入口；不推断组件阶段                           |
| F24 | [Applying typography](https://atlassian.design/foundations/typography/applying-typography)                 | 层级、阅读与中文混排、截断、缩放                                         | 文档入口；不推断组件阶段                           |
| F25 | [Product typefaces and scale](https://atlassian.design/foundations/typography/product-typefaces-and-scale) | Atlassian Sans／Mono；中文 fallback 和许可取证                           | 文档入口；不推断组件阶段                           |
| F26 | [Motion](https://atlassian.design/foundations/motion)                                                      | 状态传达与减少动效；motion token 官方 Early Access 限制独立记录          | 部分 motion tokens 为 Early Access；不外推全部条目 |
| F27 | [Applying motion](https://atlassian.design/foundations/motion/applying-motion)                             | 距离、节奏、进出和中断；不伪造工程进度                                   | 文档入口；不推断组件阶段                           |
| F28 | [Iconography](https://atlassian.design/foundations/iconography)                                            | Lucide 资源；公开 ADS 选用／语义／视觉／可访问性准则，本地维护遵仓库治理 | 文档入口；不推断组件阶段                           |
| F29 | [Illustrations](https://atlassian.design/foundations/illustrations)                                        | 辅助理解；保留真实内容，不搬用 Atlassian 品牌画面                        | 文档入口；不推断组件阶段                           |
| F30 | [Logos](https://atlassian.design/foundations/logos)                                                        | OpenDesign 与真实插件品牌；比例与主题规则                                | 文档入口；不推断组件阶段                           |
| F31 | [Elevation](https://atlassian.design/foundations/elevation)                                                | Sunken／Default／Raised／Overlay／Overflow 与阴影配对                    | 文档入口；不推断组件阶段                           |
| F32 | [Border](https://atlassian.design/foundations/border)                                                      | 静态分隔、输入、selected、focus 各有角色                                 | 文档入口；不推断组件阶段                           |
| F33 | [Radius](https://atlassian.design/foundations/radius)                                                      | 采用官方 radius 角色；先前导航采样与本次正文标注有差异，阶段待核实       | 页面／采样差异待核实；不标 Beta 或 GA              |

设计消息子类型另行逐项验收：信息、成功、警告、错误、确认与空态文案；不把一条“Content 已覆盖”代替实际页面文案审阅。当前清单不是将英文语法逐句翻译为中文 UI，而是将其内容原则映射到中文产品。

## 3. 全量 tokens 与主题核对

来源候选：官方 npm 发布的 `@atlaskit/tokens 20.9.0`，tarball SHA-256 为 `423b7f2817d6bacc9da257a818d3248ec9980d40a0b371e31ffa75329c980d0f`。未加入产品依赖。名称表从已检查的发布产物读取，不手写另一套 token 值；正式实施冻结版本时同时核对官网、元数据和各 feature flag／rollout。

| 产物                 | 去重声明名数 | 必须检查                                                                       |
| -------------------- | ------------ | ------------------------------------------------------------------------------ |
| atlassian-light      | 467          | 文本、链接、图标、边框、表面、背景、图表、遮罩、阴影、透明度、交互与品牌特有项 |
| atlassian-dark       | 467          | 与 light 名称集合一致；值独立使用，在实际表面检查 alpha 合成                   |
| atlassian-spacing    | 38           | 正负间距、别名及适用范围                                                       |
| atlassian-shape      | 11           | 边框宽度和 radius 角色                                                         |
| atlassian-typography | 23           | 字体族、字重、标题／正文／数字／代码角色                                       |
| atlassian-motion     | 84           | 时长、easing、keyframe 与组件状态；官方实验阶段另记                            |

六个产物合并为 623 个不同名称，简单相加不等于独立 token 数。Light／Dark 的声明名对称不证明用途或对比已通过。

| Token 领域                 | 采用要求                                                                | 禁止／例外                                                                  |
| -------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Text／Link／Icon           | 正文、弱化、disabled、inverse、brand、status、selected 分别使用对应角色 | 不用透明度拼任意“浅色文字”                                                  |
| Background／Surface        | 静态、raised、overlay、sunken、input、neutral、selected 及状态分开      | 不把状态底色用于任意装饰                                                    |
| Border／Focus              | 普通、输入、危险、选中、焦点独立；focus 与 selected 可同时出现          | 不用品牌描边代替全部 focus                                                  |
| Elevation／Shadow／Blanket | 对应表面与遮罩；主题和嵌套浮层组合验证                                  | 不只搬浅色阴影到深色                                                        |
| Accent／Chart              | 分类、图例、顺序和非颜色区分；未来图表也纳入                            | 不冒充状态或工程结论                                                        |
| Spacing／Shape             | 官方完整尺度和角色映射                                                  | 不保留旧值作为并行默认                                                      |
| Typography                 | 官方字体／字号／字重／行高，中文 fallback 另核实                        | 不暗中恢复 Noto Sans SC／Geist Mono 主方案                                  |
| Motion                     | 按真实阶段映射，有 reduced-motion 路径                                  | 实验字段不默认为稳定公共 API                                                |
| Rovo／品牌专属             | 保留名称登记和来源，默认不采用专属品牌值                                | 不复制 Rovo 身份和商标                                                      |
| UNSAFE 名称                | 逐项核对官方用途和阶段，不从前缀推断内部或禁止                          | utility.UNSAFE.transparent 官方用途是新旧主题兼容，不用于无此需求的普通装饰 |
| 兼容别名                   | 从冻结版本核实指向和正式名称，使用官方明确的当前映射                    | 未核实的 alias 不编造 canonical 对应                                        |
| Deprecated                 | 按官方 release phase 与迁移指导停止新增并迁移                           | 不能把 UNSAFE 或别名自动当作 Deprecated                                     |

## 4. 统一组件模板与验收包

每一项都引用主 Spec 第 7、16 节完整模板，不重复维护一份 props schema。下列包用于表格登记，**每个包都包含主题、中文、键盘、读屏、缩放、错误边界、状态样例及当前／缺失证据**：

| 包           | 附加规范与验收                                                                              |
| ------------ | ------------------------------------------------------------------------------------------- |
| A 操作       | button／link 语义、层级、尺寸、loading、防重复提交、命中区和长标签                          |
| F 表单       | label／description／error 关联，必填／只读／disabled 区别，输入法，校验与草稿、真实提交结果 |
| L 浮层       | 触发器、Portal、锚点／碰撞、层级、遮罩、滚动、Escape、焦点进入／返回、嵌套                  |
| N 导航       | 当前／选中／焦点独立，路由／同页分组，返回上下文，折叠、窄窗口和跳转链接                    |
| D 内容与数据 | 语义结构、内容层级、长值／空／错误、单位、媒体替代、选择与行操作、完整信息可达              |
| S 状态与反馈 | 真实 owner、信息级别、稳定操作身份、生命周期、播报、动作与持续记录                          |
| P 组合基础   | 有意义 DOM、token 访问、间距／重排、焦点不裁切、无额外 runtime                              |
| T 工程工具   | 与现有构建兼容、依赖影响、规则适用性、可复现来源、验证和退出条件                            |

“缺口”表示本轮源码盘点未发现可复用实现；已有能力也未逐条验证全部边界。不能因为存在 Button 文件就标记 SplitButton 完成，不能因为有 Sidebar 树就标记 TableTree 完成。

## 5. Components 总览 91 个入口

官方阶段列记录 2026-11-03 采样观察，不代表当前网站永久状态；默认“未标注／未核实”。每行继承：规范状态＝审阅稿；实施核验＝尚未逐项核验（本轮未实施），不能据此推断全部既有控件的成熟度。当前基础与采用方式分别列出。

| ID   | 官方入口                                                                                     | 官方阶段       | 验收包 | 当前基础                | 采用方式／关键要求                                                               |
| ---- | -------------------------------------------------------------------------------------------- | -------------- | ------ | ----------------------- | -------------------------------------------------------------------------------- |
| C001 | [Button](https://atlassian.design/components/button)                                         | 未标注／未核实 | A      | Button                  | 主要／次要／subtle／danger 与 loading；动作不冒充导航                            |
| C002 | [Calendar](https://atlassian.design/components/calendar)                                     | 未标注／未核实 | F      | 缺口                    | 日期网格、月份切换、不可选日期与键盘                                             |
| C003 | [Checkbox](https://atlassian.design/components/checkbox)                                     | 未标注／未核实 | F      | Checkbox                | checked／mixed／label；批量范围明确                                              |
| C004 | [Comment](https://atlassian.design/components/comment)                                       | 未标注／未核实 | D      | 缺口                    | 作者、时间、正文与回复；不新增协作功能                                           |
| C005 | [Date time picker](https://atlassian.design/components/datetime-picker)                      | 未标注／未核实 | F      | 缺口                    | 日期与时间、时区、输入格式、无效值                                               |
| C006 | [Dropdown menu](https://atlassian.design/components/dropdown-menu)                           | 未标注／未核实 | L      | DropdownMenu            | 动作／导航分组与可访问性；按 Menu 指导避免禁用项目，真实权限由业务 owner 解释    |
| C007 | [Focus ring](https://atlassian.design/components/focus-ring)                                 | Caution        | P      | Base UI 焦点            | 采用焦点原则；不引入 Caution 包                                                  |
| C008 | [Form](https://atlassian.design/components/form)                                             | 未标注／未核实 | F      | Field／Input            | 按 Form 指导：单列、标签、必填说明、邻近校验及刷新输入保护；不以未填完整禁用提交 |
| C009 | [Radio](https://atlassian.design/components/radio)                                           | 未标注／未核实 | F      | RadioGroup              | 组标签、单选、方向键与禁用                                                       |
| C010 | [Range](https://atlassian.design/components/range)                                           | 未标注／未核实 | F      | 缺口                    | 近似数值、上下限、单位、键盘与读值                                               |
| C011 | [Select](https://atlassian.design/components/select)                                         | 未标注／未核实 | F      | Select／Combobox        | 单／多选、搜索、远端、创建和值回显分开验证                                       |
| C012 | [Text area](https://atlassian.design/components/textarea)                                    | 未标注／未核实 | F      | Textarea                | 多行、长度、resize 与输入法                                                      |
| C013 | [Text field](https://atlassian.design/components/textfield)                                  | 未标注／未核实 | F      | Input                   | 前后缀、只读、错误与输入法                                                       |
| C014 | [Toggle](https://atlassian.design/components/toggle)                                         | 未标注／未核实 | F      | Switch                  | 即时二态；不能代替尚未提交的复选框                                               |
| C015 | [Avatar](https://atlassian.design/components/avatar)                                         | 未标注／未核实 | D      | Avatar 附件用例         | 人／实体标识、加载／失败与可访问名称                                             |
| C016 | [Avatar group](https://atlassian.design/components/avatar-group)                             | 未标注／未核实 | D      | 缺口                    | 堆叠、溢出数量与完整名单可达                                                     |
| C017 | [Icon](https://atlassian.design/components/icon)                                             | Beta           | D      | Lucide 现有             | Lucide 资源；公开 ADS 选用／视觉／可访问性；本地维护依仓库治理                   |
| C018 | [Image](https://atlassian.design/components/image)                                           | Beta           | D      | 图片呈现                | 替代文本、主题资产、比例、失败和原图色彩                                         |
| C019 | [Object](https://atlassian.design/components/object)                                         | 未标注／未核实 | D      | 领域图标组合            | 采用对象识别原则，OpenDesign 领域资产不冒充 Atlassian 类型                       |
| C020 | [Logo](https://atlassian.design/components/logo)                                             | 未标注／未核实 | D      | 品牌资源                | 保留 OpenDesign／真实软件 logo；不复制 Atlassian 商标                            |
| C021 | [Tile](https://atlassian.design/components/tile)                                             | 未标注／未核实 | D      | 卡片图标组合            | 对象资产容器；不替代整张业务卡片                                                 |
| C022 | [Badge](https://atlassian.design/components/badge)                                           | 未标注／未核实 | S      | Badge                   | 仅计数含义；与状态、分类区别                                                     |
| C023 | [Date label](https://atlassian.design/components/date-label)                                 | 未标注／未核实 | S      | 缺口                    | 日期与到期语义；非交互标签                                                       |
| C024 | [Lozenge](https://atlassian.design/components/lozenge)                                       | 未标注／未核实 | S      | StatusBadge 产品组合    | 状态语义、图标与可读文字，长值处理                                               |
| C025 | [Tag](https://atlassian.design/components/tag)                                               | 未标注／未核实 | D      | Badge／引用组合         | 分类／实体标签、链接与移除互不混淆                                               |
| C026 | [Tag group](https://atlassian.design/components/tag-group)                                   | 未标注／未核实 | D      | 标签布局组合            | 换行、间距、溢出和完整内容可达                                                   |
| C027 | [Page](https://atlassian.design/components/page)                                             | Caution        | N      | 页面布局                | 保留布局 A，以现有布局承接；不新增 Caution 包                                    |
| C028 | [Page header](https://atlassian.design/components/page-header)                               | 未标注／未核实 | N      | 各业务 Header           | 标题、描述、搜索与动作分组，不强行同字段                                         |
| C029 | [Panel](https://atlassian.design/components/panel)                                           | Beta           | L      | Resizable／Sheet        | 并排上下文、关闭／展开、宽度与窄窗口                                             |
| C030 | [Progress bar](https://atlassian.design/components/progress-bar)                             | 未标注／未核实 | S      | Progress                | 真实百分比与不确定进度分开，取消独立                                             |
| C031 | [Skeleton](https://atlassian.design/components/skeleton)                                     | Early access   | S      | Skeleton                | 结构占位，加载完成切换与减少动态效果；官方 Early access                          |
| C032 | [Spinner](https://atlassian.design/components/spinner)                                       | 未标注／未核实 | S      | Spinner                 | 短加载、可访问名称、不嵌套重复播报                                               |
| C033 | [Banner](https://atlassian.design/components/banner)                                         | 未标注／未核实 | S      | Alert 局部组合          | 应用级持续影响；独立布局占位，不能等同 Toast                                     |
| C034 | [Empty state](https://atlassian.design/components/empty-state)                               | 未标注／未核实 | S      | 空态产品组合            | 初次为空／无匹配按 Empty state；读取失败或权限问题按对应消息处理，不混成空态     |
| C035 | [Flag](https://atlassian.design/components/flag)                                             | 未标注／未核实 | S      | Toast                   | ADAPT-01 中上方；生命周期、动作和持续信息遵主文第 9 节                           |
| C036 | [Inline message](https://atlassian.design/components/inline-message)                         | 未标注／未核实 | S      | Alert 产品组合          | 邻近轻量问题，显示说明与下一步                                                   |
| C037 | [Modal dialog](https://atlassian.design/components/modal-dialog)                             | 未标注／未核实 | L      | Dialog／AlertDialog     | 按 Modal 指导一次一个，标题／关闭／焦点／页脚；真实工程审批 contract 保留        |
| C038 | [Spotlight](https://atlassian.design/components/spotlight)                                   | 未标注／未核实 | L      | 缺口                    | 可跳过引导、目标存在、焦点返回；不以旧 onboarding 新建                           |
| C039 | [Section message](https://atlassian.design/components/section-message)                       | 未标注／未核实 | S      | Alert 产品组合          | 区域持续说明；不是全局事件通知                                                   |
| C040 | [Breadcrumbs](https://atlassian.design/components/breadcrumbs)                               | 未标注／未核实 | N      | 缺口                    | 层级、折叠、当前项；不新增业务层级                                               |
| C041 | [Link](https://atlassian.design/components/link)                                             | 未标注／未核实 | A      | Next Link／anchor       | 位置改变用链接、外链目的明确                                                     |
| C042 | [Menu](https://atlassian.design/components/menu)                                             | 未标注／未核实 | N      | Dropdown／Sidebar       | 导航项与动作项语义；分组标题不可交互                                             |
| C043 | [Navigation system](https://atlassian.design/components/navigation-system)                   | 未标注／未核实 | N      | Sidebar＋会话树         | 采用导航／区域原则，保留布局 A；顶部模块导航不采用                               |
| C044 | [Pagination](https://atlassian.design/components/pagination)                                 | 未标注／未核实 | N      | 产品分页组合            | 当前页、总数未知、首尾、切页焦点与选择范围                                       |
| C045 | [Tabs](https://atlassian.design/components/tabs)                                             | 未标注／未核实 | N      | Tabs                    | 同页分组、方向键与活动项；不替代全局路由                                         |
| C046 | [Blanket](https://atlassian.design/components/blanket)                                       | 未标注／未核实 | L      | Dialog overlay          | 阻隔背景、遮罩与内容层级和滚动                                                   |
| C047 | [Drawer](https://atlassian.design/components/drawer)                                         | Caution        | L      | Sheet                   | 采用侧向上下文原则，避免新依赖 Caution 包                                        |
| C048 | [Inline dialog](https://atlassian.design/components/inline-dialog)                           | Caution        | L      | Popover                 | 紧凑有交互内容；用现有 owner，避免 Caution 包                                    |
| C049 | [Popup](https://atlassian.design/components/popup)                                           | 未标注／未核实 | L      | Popover                 | 锚点、碰撞、Portal、尺寸和关闭                                                   |
| C050 | [Tooltip](https://atlassian.design/components/tooltip)                                       | 未标注／未核实 | L      | Tooltip                 | 无交互、可聚焦触发、非唯一关键信息来源                                           |
| C051 | [Overview](https://atlassian.design/components/primitives/overview)                          | 未标注／未核实 | P      | Tailwind／语义元素      | 采用组合原则，不逐 API 复制 Atlaskit                                             |
| C052 | [Box](https://atlassian.design/components/primitives/box)                                    | 未标注／未核实 | P      | 语义容器                | 容器、token 与合理 DOM                                                           |
| C053 | [Inline](https://atlassian.design/components/primitives/inline)                              | 未标注／未核实 | P      | flex 布局               | 横排、换行、对齐与间距                                                           |
| C054 | [Stack](https://atlassian.design/components/primitives/stack)                                | 未标注／未核实 | P      | flex 布局               | 纵向节奏与相关内容分组                                                           |
| C055 | [Flex](https://atlassian.design/components/primitives/flex)                                  | Beta           | P      | Tailwind flex           | 弹性布局与 shrink／min-width                                                     |
| C056 | [Grid](https://atlassian.design/components/primitives/grid)                                  | Beta           | P      | Tailwind grid           | 二维布局和重排                                                                   |
| C057 | [Bleed](https://atlassian.design/components/primitives/bleed)                                | 未标注／未核实 | P      | 布局样式                | 负空间仅限明确容器；不能裁切焦点                                                 |
| C058 | [XCSS](https://atlassian.design/components/primitives/xcss)                                  | Caution        | T      | Tailwind／CSS variables | 保留 token-first 原则，不迁移 Caution CSS-in-JS API                              |
| C059 | [Responsive](https://atlassian.design/components/primitives/responsive)                      | 未标注／未核实 | P      | 现有响应布局            | 重排而非删功能；viewport 与内容区分别考虑                                        |
| C060 | [Text](https://atlassian.design/components/primitives/text)                                  | Beta           | D      | 文本样式                | 官方正文 roles 与语义 DOM                                                        |
| C061 | [MetricText](https://atlassian.design/components/primitives/metric-text)                     | Beta           | D      | 缺口                    | 指标数字、单位、辅助描述与 tabular 数字                                          |
| C062 | [Pressable](https://atlassian.design/components/primitives/pressable)                        | 未标注／未核实 | A      | Base UI Button          | 自定义动作保持 button、键盘与状态                                                |
| C063 | [Anchor](https://atlassian.design/components/primitives/anchor)                              | 未标注／未核实 | A      | Next Link／anchor       | 导航语义与可访问名称                                                             |
| C064 | [Focusable](https://atlassian.design/components/primitives/focusable)                        | 未标注／未核实 | P      | Base UI 焦点            | 清晰 focus-visible、不改变选中语义                                               |
| C065 | [Progress indicator](https://atlassian.design/components/progress-indicator)                 | 未标注／未核实 | N      | 缺口                    | 步骤位置与可达标签；非后台百分比                                                 |
| C066 | [Progress tracker](https://atlassian.design/components/progress-tracker)                     | 未标注／未核实 | N      | 缺口                    | 已完成／当前／未完成／错误步骤与前后导航                                         |
| C067 | [Code](https://atlassian.design/components/code)                                             | 未标注／未核实 | D      | assistant-ui Markdown   | 行内／代码块、横向溢出、复制、Mono 与真实内容                                    |
| C068 | [Dynamic table](https://atlassian.design/components/dynamic-table)                           | 未标注／未核实 | D      | DocumentTable 产品组合  | 排序、分页、行操作与选择；现有表尚非完整通用动态表                               |
| C069 | [Heading](https://atlassian.design/components/heading)                                       | Beta           | D      | 语义标题                | 官方级别样式与真实标题层级独立                                                   |
| C070 | [Inline edit](https://atlassian.design/components/inline-edit)                               | 未标注／未核实 | F      | 缺口                    | 读／编辑／校验／保存／取消与草稿保护                                             |
| C071 | [Table](https://atlassian.design/components/table)                                           | Caution        | D      | Table                   | 语义表、表头、行状态、溢出；不引入 Caution 包                                    |
| C072 | [Table tree](https://atlassian.design/components/table-tree)                                 | 未标注／未核实 | D      | 缺口                    | 树层级、展开、行列关联与键盘；会话树不充数                                       |
| C073 | [Visually hidden](https://atlassian.design/components/visually-hidden)                       | 未标注／未核实 | P      | sr-only                 | 辅助文字、不造成无标签动作或不可见焦点                                           |
| C074 | [CSS](https://atlassian.design/components/css)                                               | Beta           | T      | Tailwind v4             | 保留约束目标，不采用 Compiled CSS-in-JS                                          |
| C075 | [CSS reset](https://atlassian.design/components/css-reset)                                   | 未标注／未核实 | T      | Tailwind preflight      | 审计 reset 与表单／正文；不叠加第二套 reset                                      |
| C076 | [Design tokens](https://atlassian.design/components/tokens)                                  | 未标注／未核实 | T      | globals.css             | 同源全量索引与语义映射，主题由 next-themes 唯一持有                              |
| C077 | [Entry Points](https://atlassian.design/components/entry-points)                             | Beta           | T      | 当前构建入口            | 理解分包原则；不照搬 Atlassian 运行平台，官方 Beta                               |
| C078 | [Motion](https://atlassian.design/components/motion)                                         | 未标注／未核实 | P      | CSS／现有动画           | 采用动效规范与减少动效；不自动引入实验 token                                     |
| C079 | [Popper](https://atlassian.design/components/popper)                                         | 未标注／未核实 | L      | Base UI 定位            | 沿用 owner 碰撞与锚点，不再包一层定位 runtime                                    |
| C080 | [Portal](https://atlassian.design/components/portal)                                         | Deprecated     | L      | Base UI Portal          | 保留能力；官方包 Deprecated，不引入                                              |
| C081 | [Pragmatic drag and drop](https://atlassian.design/components/pragmatic-drag-and-drop)       | 未标注／未核实 | A      | 现有排序产品组合        | 采用设计与可访问替代规范；库选型留待获批计划                                     |
| C082 | [App provider](https://atlassian.design/components/app-provider)                             | Beta           | T      | 现有 providers          | 保留 next-themes＋Base UI＋唯一 assistant runtime，不平行 provider               |
| C083 | [ESLint plugin](https://atlassian.design/components/eslint-plugin-design-system)             | 未标注／未核实 | T      | 现有 ESLint             | 逐条区分原则可迁移与 Atlaskit 专属规则                                           |
| C084 | [Storybook addon](https://atlassian.design/components/storybook-addon-design-system)         | 未标注／未核实 | T      | 现有预览／测试          | 需要主题与状态样例；工具是否接入按依赖适配，未安装                               |
| C085 | [Stylelint plugin](https://atlassian.design/components/stylelint-design-system)              | 未标注／未核实 | T      | 当前样式检查            | 评估 CSS variables／Tailwind 适配，不盲装                                        |
| C086 | [UI Styling Standard](https://atlassian.design/components/eslint-plugin-ui-styling-standard) | 未标注／未核实 | T      | ESLint／工程规范        | 逐条评估，Atlassian 工具链不是本项目强制技术栈                                   |
| C087 | [Atlassian navigation](https://atlassian.design/components/atlassian-navigation)             | Deprecated     | N      | Sidebar                 | Deprecated；只读迁移参考，不新增顶部模块导航                                     |
| C088 | [Layout grid](https://atlassian.design/components/grid)                                      | Deprecated     | P      | Tailwind grid           | Deprecated；使用当前布局原则，不新增旧库                                         |
| C089 | [Onboarding (spotlight)](https://atlassian.design/components/onboarding)                     | Deprecated     | L      | 缺口                    | Deprecated；保留迁移说明，新规范参考 Spotlight                                   |
| C090 | [Page layout](https://atlassian.design/components/page-layout)                               | Deprecated     | N      | 当前布局                | Deprecated；不用旧包重建当前结构                                                 |
| C091 | [Side navigation](https://atlassian.design/components/side-navigation)                       | Deprecated     | N      | Sidebar                 | Deprecated 包不新增；保留左侧布局与导航原则                                      |

## 6. 展开导航的 124 个子入口

这些条目逐项独立登记，复用所属条目的模板及验收包；并不强制一入口对应一个本地文件／wrapper。每行继承规范状态＝审阅稿、实施核验＝尚未逐项核验（本轮未实施）；官方阶段单列。工具规则是采用评估，不能当作已安装 lint 配置。

| ID   | 官方子入口                                                                                                                                                 | 所属入口／包               | 官方阶段       | 项目采用／适用性                                                                    |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------- | -------------- | ----------------------------------------------------------------------------------- |
| S001 | [Icon button](https://atlassian.design/components/button/icon-button)                                                                                      | Button／A                  | 未标注／未核实 | 继承操作包；此变体单列状态样例，不以普通 Button 用例代替                            |
| S002 | [Link button](https://atlassian.design/components/button/link-button)                                                                                      | Button／A                  | 未标注／未核实 | 继承操作包；此变体单列状态样例，不以普通 Button 用例代替                            |
| S003 | [Link icon button](https://atlassian.design/components/button/link-icon-button)                                                                            | Button／A                  | 未标注／未核实 | 继承操作包；此变体单列状态样例，不以普通 Button 用例代替                            |
| S004 | [Split button](https://atlassian.design/components/button/split-button)                                                                                    | Button／A                  | 未标注／未核实 | 继承操作包；此变体单列状态样例，不以普通 Button 用例代替                            |
| S005 | [Filter button](https://atlassian.design/components/button/filter-button)                                                                                  | Button／A                  | 未标注／未核实 | 继承操作包；此变体单列状态样例，不以普通 Button 用例代替                            |
| S006 | [Button group](https://atlassian.design/components/button/button-group)                                                                                    | Button／A                  | 未标注／未核实 | 继承操作包；此变体单列状态样例，不以普通 Button 用例代替                            |
| S007 | [Button (legacy)](https://atlassian.design/components/button/button-legacy)                                                                                | Button／A                  | Caution        | Caution 旧 API 不新增，采用现有 Button owner 的现代变体                             |
| S008 | [Date picker](https://atlassian.design/components/datetime-picker/date-picker)                                                                             | Date time picker／F        | 未标注／未核实 | 继承 Date time picker 规范与验收包；补齐该变体专属状态及误用例                      |
| S009 | [Time picker](https://atlassian.design/components/datetime-picker/time-picker)                                                                             | Date time picker／F        | 未标注／未核实 | 继承 Date time picker 规范与验收包；补齐该变体专属状态及误用例                      |
| S010 | [Dropdown item](https://atlassian.design/components/dropdown-menu/dropdown-item)                                                                           | Dropdown menu／L           | 未标注／未核实 | 继承 Dropdown menu 规范与验收包；补齐该变体专属状态及误用例                         |
| S011 | [Dropdown item checkbox](https://atlassian.design/components/dropdown-menu/dropdown-item-checkbox)                                                         | Dropdown menu／L           | 未标注／未核实 | 继承 Dropdown menu 规范与验收包；补齐该变体专属状态及误用例                         |
| S012 | [Dropdown item radio](https://atlassian.design/components/dropdown-menu/dropdown-item-radio)                                                               | Dropdown menu／L           | 未标注／未核实 | 继承 Dropdown menu 规范与验收包；补齐该变体专属状态及误用例                         |
| S013 | [Radio group](https://atlassian.design/components/radio/radio-group)                                                                                       | Radio／F                   | 未标注／未核实 | 继承 Radio 规范与验收包；补齐该变体专属状态及误用例                                 |
| S014 | [Async creatable select](https://atlassian.design/components/select/async-creatable-select)                                                                | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S015 | [Async select](https://atlassian.design/components/select/async-select)                                                                                    | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S016 | [Checkbox select](https://atlassian.design/components/select/checkbox-select)                                                                              | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S017 | [Country select](https://atlassian.design/components/select/country-select)                                                                                | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S018 | [Creatable select](https://atlassian.design/components/select/creatable-select)                                                                            | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S019 | [Popup select](https://atlassian.design/components/select/popup-select)                                                                                    | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S020 | [Radio select](https://atlassian.design/components/select/radio-select)                                                                                    | Select／F                  | 未标注／未核实 | 继承表单包；单／多选、远端竞态、创建权限和值身份按变体区分                          |
| S021 | [Avatar content](https://atlassian.design/components/avatar/avatar-content)                                                                                | Avatar／D                  | 未标注／未核实 | 继承 Avatar 规范与验收包；补齐该变体专属状态及误用例                                |
| S022 | [Avatar item](https://atlassian.design/components/avatar/avatar-item)                                                                                      | Avatar／D                  | 未标注／未核实 | 继承 Avatar 规范与验收包；补齐该变体专属状态及误用例                                |
| S023 | [Avatar skeleton](https://atlassian.design/components/avatar/avatar-skeleton)                                                                              | Avatar／D                  | 未标注／未核实 | 继承 Avatar 规范与验收包；补齐该变体专属状态及误用例                                |
| S024 | [Icon tile](https://atlassian.design/components/icon/icon-tile)                                                                                            | Icon／D                    | 未标注／未核实 | 继承 Icon 规范与验收包；补齐该变体专属状态及误用例                                  |
| S025 | [Object tile](https://atlassian.design/components/object/object-tile)                                                                                      | Object／D                  | 未标注／未核实 | 继承 Object 规范与验收包；补齐该变体专属状态及误用例                                |
| S026 | [Date label dropdown trigger](https://atlassian.design/components/date-label/date-label-dropdown-trigger)                                                  | Date label／S              | 未标注／未核实 | 继承 Date label 规范与验收包；补齐该变体专属状态及误用例                            |
| S027 | [Lozenge dropdown trigger](https://atlassian.design/components/lozenge/lozenge-dropdown-trigger)                                                           | Lozenge／S                 | 未标注／未核实 | 继承 Lozenge 规范与验收包；补齐该变体专属状态及误用例                               |
| S028 | [Avatar tag](https://atlassian.design/components/tag/avatar-tag)                                                                                           | Tag／D                     | 未标注／未核实 | 继承 Tag 规范与验收包；补齐该变体专属状态及误用例                                   |
| S029 | [Success progress bar](https://atlassian.design/components/progress-bar/success-progress-bar)                                                              | Progress bar／S            | 未标注／未核实 | 继承 Progress bar 规范与验收包；补齐该变体专属状态及误用例                          |
| S030 | [Transparent progress bar](https://atlassian.design/components/progress-bar/transparent-progress-bar)                                                      | Progress bar／S            | 未标注／未核实 | 继承 Progress bar 规范与验收包；补齐该变体专属状态及误用例                          |
| S031 | [Auto dismiss flag](https://atlassian.design/components/flag/auto-dismiss-flag)                                                                            | Flag／S                    | 未标注／未核实 | 反馈生命周期／分组由主文第 9 节统一；ADAPT-01 top-center                            |
| S032 | [Flag group](https://atlassian.design/components/flag/flag-group)                                                                                          | Flag／S                    | 未标注／未核实 | 反馈生命周期／分组由主文第 9 节统一；ADAPT-01 top-center                            |
| S033 | [Flags provider](https://atlassian.design/components/flag/flags-provider)                                                                                  | Flag／S                    | 未标注／未核实 | 反馈生命周期／分组由主文第 9 节统一；ADAPT-01 top-center                            |
| S034 | [Breadcrumbs](https://atlassian.design/components/breadcrumbs/breadcrumbs)                                                                                 | Breadcrumbs／N             | Beta           | 继承 Breadcrumbs 规范与验收包；补齐该变体专属状态及误用例                           |
| S035 | [Show](https://atlassian.design/components/primitives/responsive/show)                                                                                     | Responsive／P              | 未标注／未核实 | 继承组合包；隐藏不丢关键功能，断点按可用区域验证                                    |
| S036 | [Hide](https://atlassian.design/components/primitives/responsive/hide)                                                                                     | Responsive／P              | 未标注／未核实 | 继承组合包；隐藏不丢关键功能，断点按可用区域验证                                    |
| S037 | [Breakpoints](https://atlassian.design/components/primitives/responsive/breakpoints)                                                                       | Responsive／P              | 未标注／未核实 | 继承组合包；隐藏不丢关键功能，断点按可用区域验证                                    |
| S038 | [Code block](https://atlassian.design/components/code/code-block)                                                                                          | Code／D                    | 未标注／未核实 | 继承 Code 规范与验收包；补齐该变体专属状态及误用例                                  |
| S039 | [Inline editable text field](https://atlassian.design/components/inline-edit/inline-editable-textfield)                                                    | Inline edit／F             | 未标注／未核实 | 继承 Inline edit 规范与验收包；补齐该变体专属状态及误用例                           |
| S040 | [Consistent css prop usage](https://atlassian.design/components/eslint-plugin-design-system/consistent-css-prop-usage)                                     | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S041 | [Ensure design token usage](https://atlassian.design/components/eslint-plugin-design-system/ensure-design-token-usage)                                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S042 | [Ensure design token usage preview](https://atlassian.design/components/eslint-plugin-design-system/ensure-design-token-usage-preview)                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S043 | [Ensure icon color](https://atlassian.design/components/eslint-plugin-design-system/ensure-icon-color)                                                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S044 | [Expand motion shorthand](https://atlassian.design/components/eslint-plugin-design-system/expand-motion-shorthand)                                         | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S045 | [Icon label](https://atlassian.design/components/eslint-plugin-design-system/icon-label)                                                                   | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S046 | [No banned imports](https://atlassian.design/components/eslint-plugin-design-system/no-banned-imports)                                                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S047 | [No css tagged template expression](https://atlassian.design/components/eslint-plugin-design-system/no-css-tagged-template-expression)                     | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S048 | [No dark theme vr tests](https://atlassian.design/components/eslint-plugin-design-system/no-dark-theme-vr-tests)                                           | ESLint plugin／T           | 未标注／未核实 | Atlassian 专属测试约定不照搬；本项目仍须 Light／Dark 验收                           |
| S049 | [No deprecated apis](https://atlassian.design/components/eslint-plugin-design-system/no-deprecated-apis)                                                   | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S050 | [No deprecated design token usage](https://atlassian.design/components/eslint-plugin-design-system/no-deprecated-design-token-usage)                       | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S051 | [No deprecated imports](https://atlassian.design/components/eslint-plugin-design-system/no-deprecated-imports)                                             | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S052 | [No direct use of web platform drag and drop](https://atlassian.design/components/eslint-plugin-design-system/no-direct-use-of-web-platform-drag-and-drop) | ESLint plugin／T           | 未标注／未核实 | 库清单是官方工程约束；评估现有 owner，交互与可访问结果必须符合                      |
| S053 | [No empty styled expression](https://atlassian.design/components/eslint-plugin-design-system/no-empty-styled-expression)                                   | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S054 | [No exported css](https://atlassian.design/components/eslint-plugin-design-system/no-exported-css)                                                         | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S055 | [No exported keyframes](https://atlassian.design/components/eslint-plugin-design-system/no-exported-keyframes)                                             | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S056 | [No html anchor](https://atlassian.design/components/eslint-plugin-design-system/no-html-anchor)                                                           | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S057 | [No html button](https://atlassian.design/components/eslint-plugin-design-system/no-html-button)                                                           | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S058 | [No invalid css map](https://atlassian.design/components/eslint-plugin-design-system/no-invalid-css-map)                                                   | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S059 | [No keyframes tagged template expression](https://atlassian.design/components/eslint-plugin-design-system/no-keyframes-tagged-template-expression)         | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S060 | [No icon spacing prop](https://atlassian.design/components/eslint-plugin-design-system/no-icon-spacing-prop)                                               | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S061 | [No margin](https://atlassian.design/components/eslint-plugin-design-system/no-margin)                                                                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S062 | [No nested styles](https://atlassian.design/components/eslint-plugin-design-system/no-nested-styles)                                                       | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S063 | [No physical properties](https://atlassian.design/components/eslint-plugin-design-system/no-physical-properties)                                           | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S064 | [No separator with list elements](https://atlassian.design/components/eslint-plugin-design-system/no-separator-with-list-elements)                         | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S065 | [No styled tagged template expression](https://atlassian.design/components/eslint-plugin-design-system/no-styled-tagged-template-expression)               | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S066 | [No unsafe design token usage](https://atlassian.design/components/eslint-plugin-design-system/no-unsafe-design-token-usage)                               | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S067 | [No unsafe style overrides](https://atlassian.design/components/eslint-plugin-design-system/no-unsafe-style-overrides)                                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S068 | [No unsupported drag and drop libraries](https://atlassian.design/components/eslint-plugin-design-system/no-unsupported-drag-and-drop-libraries)           | ESLint plugin／T           | 未标注／未核实 | 库清单是官方工程约束；评估现有 owner，交互与可访问结果必须符合                      |
| S069 | [Prefer primitives](https://atlassian.design/components/eslint-plugin-design-system/prefer-primitives)                                                     | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S070 | [Use button group label](https://atlassian.design/components/eslint-plugin-design-system/use-button-group-label)                                           | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S071 | [Use cx function in xcss](https://atlassian.design/components/eslint-plugin-design-system/use-cx-function-in-xcss)                                         | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S072 | [Use datetime picker calendar button](https://atlassian.design/components/eslint-plugin-design-system/use-datetime-picker-calendar-button)                 | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S073 | [Use drawer label](https://atlassian.design/components/eslint-plugin-design-system/use-drawer-label)                                                       | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S074 | [Use heading](https://atlassian.design/components/eslint-plugin-design-system/use-heading)                                                                 | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S075 | [Use heading level in spotlight card](https://atlassian.design/components/eslint-plugin-design-system/use-heading-level-in-spotlight-card)                 | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S076 | [Use href in link item](https://atlassian.design/components/eslint-plugin-design-system/use-href-in-link-item)                                             | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S077 | [Use latest xcss syntax](https://atlassian.design/components/eslint-plugin-design-system/use-latest-xcss-syntax)                                           | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S078 | [Use latest xcss syntax typography](https://atlassian.design/components/eslint-plugin-design-system/use-latest-xcss-syntax-typography)                     | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S079 | [Use menu section title](https://atlassian.design/components/eslint-plugin-design-system/use-menu-section-title)                                           | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S080 | [Use modal dialog close button](https://atlassian.design/components/eslint-plugin-design-system/use-modal-dialog-close-button)                             | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S081 | [Use onboarding spotlight label](https://atlassian.design/components/eslint-plugin-design-system/use-onboarding-spotlight-label)                           | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S082 | [Use popup label](https://atlassian.design/components/eslint-plugin-design-system/use-popup-label)                                                         | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S083 | [Use pressable motion](https://atlassian.design/components/eslint-plugin-design-system/use-pressable-motion)                                               | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S084 | [Use primitives](https://atlassian.design/components/eslint-plugin-design-system/use-primitives)                                                           | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S085 | [Use primitives text](https://atlassian.design/components/eslint-plugin-design-system/use-primitives-text)                                                 | ESLint plugin／T           | 未标注／未核实 | 不照搬 Atlaskit／Compiled import 规则；以 Base UI／Tailwind owner 和 token 约束承接 |
| S086 | [Use tag group label](https://atlassian.design/components/eslint-plugin-design-system/use-tag-group-label)                                                 | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S087 | [Use tokens motion](https://atlassian.design/components/eslint-plugin-design-system/use-tokens-motion)                                                     | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S088 | [Use tokens space](https://atlassian.design/components/eslint-plugin-design-system/use-tokens-space)                                                       | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S089 | [Use tokens typography](https://atlassian.design/components/eslint-plugin-design-system/use-tokens-typography)                                             | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S090 | [Use visually hidden](https://atlassian.design/components/eslint-plugin-design-system/use-visually-hidden)                                                 | ESLint plugin／T           | 未标注／未核实 | 采用相应语义／可访问性／token 检查目标；先验证本项目 lint 适配，不盲启用            |
| S091 | [Benefits modal](https://atlassian.design/components/onboarding/benefits-modal)                                                                            | Onboarding (spotlight)／L  | Deprecated     | Deprecated 父项禁止新增；新引导采用 Spotlight 规范                                  |
| S092 | [Spotlight card](https://atlassian.design/components/onboarding/spotlight-card)                                                                            | Onboarding (spotlight)／L  | Deprecated     | Deprecated 父项禁止新增；新引导采用 Spotlight 规范                                  |
| S093 | [Grid](https://atlassian.design/components/page/grid)                                                                                                      | Page／N                    | 未标注／未核实 | Caution 父项迁移参考；现有 Tailwind grid 承接，不引入旧布局包                       |
| S094 | [Grid column](https://atlassian.design/components/page/grid-column)                                                                                        | Page／N                    | 未标注／未核实 | Caution 父项迁移参考；现有 Tailwind grid 承接，不引入旧布局包                       |
| S095 | [Layout](https://atlassian.design/components/navigation-system/layout)                                                                                     | Navigation system／N       | 未标注／未核实 | 映射当前单侧栏、内容与按需右栏；不复制官网所有区域                                  |
| S096 | [Side nav items](https://atlassian.design/components/navigation-system/side-nav-items)                                                                     | Navigation system／N       | 未标注／未核实 | 映射当前单侧栏、内容与按需右栏；不复制官网所有区域                                  |
| S097 | [Top nav items](https://atlassian.design/components/navigation-system/top-nav-items)                                                                       | Navigation system／N       | 未标注／未核实 | 记录官方规范；布局 A 不新增顶部模块导航，必要顶部原生控制维持原 owner               |
| S098 | [Examples](https://atlassian.design/components/pragmatic-drag-and-drop/examples)                                                                           | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S099 | [Tutorial](https://atlassian.design/components/pragmatic-drag-and-drop/tutorial)                                                                           | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S100 | [Core package](https://atlassian.design/components/pragmatic-drag-and-drop/core-package)                                                                   | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S101 | [Optional packages](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages)                                                         | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S102 | [Web platform design constraints](https://atlassian.design/components/pragmatic-drag-and-drop/web-platform-design-constraints)                             | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S103 | [Design guidelines](https://atlassian.design/components/pragmatic-drag-and-drop/design-guidelines)                                                         | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S104 | [Accessibility guidelines](https://atlassian.design/components/pragmatic-drag-and-drop/accessibility-guidelines)                                           | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S105 | [Adapters](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/adapters)                                                              | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S106 | [Drop targets](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/drop-targets)                                                      | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S107 | [Monitors](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/monitors)                                                              | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S108 | [Utilities](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/utilities)                                                            | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S109 | [Events](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/events)                                                                  | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S110 | [Reconciliation](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/reconciliation)                                                  | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S111 | [UI frameworks](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/UI-frameworks)                                                    | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S112 | [Recipes](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/recipes)                                                                | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S113 | [Testing](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/testing)                                                                | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S114 | [Upgrade guides](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/upgrade-guides)                                                  | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S115 | [Changelog](https://atlassian.design/components/pragmatic-drag-and-drop/core-package/changelog)                                                            | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S116 | [Flourish](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/flourish)                                                         | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S117 | [React accessibility](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/react-accessibility)                                   | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S118 | [Hitbox](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/hitbox)                                                             | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S119 | [React drop indicator](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/react-drop-indicator)                                 | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S120 | [Auto scroll](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/auto-scroll)                                                   | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S121 | [Live region](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/live-region)                                                   | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S122 | [React beautiful dnd migration](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/react-beautiful-dnd-migration)               | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S123 | [React beautiful dnd autoscroll](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/react-beautiful-dnd-autoscroll)             | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |
| S124 | [Unit testing](https://atlassian.design/components/pragmatic-drag-and-drop/optional-packages/unit-testing)                                                 | Pragmatic drag and drop／A | 未标注／未核实 | 纳入拖动规范／工具评估；同等替代操作、放置反馈、取消与读屏；未引入依赖              |

## 7. MCP 119 个导出记录对账

来源：当前 ADS MCP 的 `ads_get_all_components` 随包元数据。它不是当前官网的完整发布清单；例如官网已出现的 Async creatable select、按钮新变体与部分导航不在这一批记录内。119 行逐项保留名称与官方 package，用于发现遗漏；不复制 props、不生成本地平行 API。

各记录继承规范状态＝审阅稿；官方阶段＝未核实（不得从 package 名推断）；实施核验＝尚未逐项核验（本轮未实施）。包名是溯源，**不是待安装依赖清单**。同一 package 的记录继承第 5 节对应族的采用规则，另需该导出的结构与状态样例。

| ID   | 元数据导出                | 官方 package                   | 采用位置                                      |
| ---- | ------------------------- | ------------------------------ | --------------------------------------------- |
| M001 | Avatar                    | `@atlaskit/avatar`             | Avatar；D 包                                  |
| M002 | AvatarGroup               | `@atlaskit/avatar-group`       | Avatar group；D 包                            |
| M003 | Badge                     | `@atlaskit/badge`              | Badge；S 包                                   |
| M004 | Banner                    | `@atlaskit/banner`             | Banner；S 包                                  |
| M005 | Blanket                   | `@atlaskit/blanket`            | Blanket；L 包                                 |
| M006 | Breadcrumbs               | `@atlaskit/breadcrumbs`        | Breadcrumbs；N 包                             |
| M007 | BreadcrumbsItem           | `@atlaskit/breadcrumbs`        | Breadcrumbs；N 包                             |
| M008 | ButtonGroup               | `@atlaskit/button`             | Button；A 包                                  |
| M009 | Button                    | `@atlaskit/button`             | Button；A 包                                  |
| M010 | IconButton                | `@atlaskit/button`             | Button；A 包                                  |
| M011 | Calendar                  | `@atlaskit/calendar`           | Calendar；F 包                                |
| M012 | Checkbox                  | `@atlaskit/checkbox`           | Checkbox；F 包                                |
| M013 | Code                      | `@atlaskit/code`               | Code；D 包                                    |
| M014 | CodeBlock                 | `@atlaskit/code`               | Code；D 包                                    |
| M015 | Comment                   | `@atlaskit/comment`            | Comment；D 包                                 |
| M016 | DatePicker                | `@atlaskit/datetime-picker`    | Date time picker；F 包                        |
| M017 | DateTimePicker            | `@atlaskit/datetime-picker`    | Date time picker；F 包                        |
| M018 | TimePicker                | `@atlaskit/datetime-picker`    | Date time picker；F 包                        |
| M019 | DropdownItem              | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M020 | DropdownItemCheckbox      | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M021 | DropdownItemCheckboxGroup | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M022 | DropdownItemGroup         | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M023 | DropdownItemRadio         | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M024 | DropdownItemRadioGroup    | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M025 | DropdownMenu              | `@atlaskit/dropdown-menu`      | Dropdown menu；L 包                           |
| M026 | EmptyState                | `@atlaskit/empty-state`        | Empty state；S 包                             |
| M027 | Flag                      | `@atlaskit/flag`               | Flag；S 包                                    |
| M028 | CharacterCounter          | `@atlaskit/form`               | Form；F 包                                    |
| M029 | CharacterCounterField     | `@atlaskit/form`               | Form；F 包                                    |
| M030 | CheckboxField             | `@atlaskit/form`               | Form；F 包                                    |
| M031 | ErrorMessage              | `@atlaskit/form`               | Form；F 包                                    |
| M032 | Field                     | `@atlaskit/form`               | Form；F 包                                    |
| M033 | Fieldset                  | `@atlaskit/form`               | Form；F 包                                    |
| M034 | Form                      | `@atlaskit/form`               | Form；F 包                                    |
| M035 | FormFooter                | `@atlaskit/form`               | Form；F 包                                    |
| M036 | FormHeader                | `@atlaskit/form`               | Form；F 包                                    |
| M037 | FormSection               | `@atlaskit/form`               | Form；F 包                                    |
| M038 | HelperMessage             | `@atlaskit/form`               | Form；F 包                                    |
| M039 | Label                     | `@atlaskit/form`               | Form；F 包                                    |
| M040 | Legend                    | `@atlaskit/form`               | Form；F 包                                    |
| M041 | MessageWrapper            | `@atlaskit/form`               | Form；F 包                                    |
| M042 | RangeField                | `@atlaskit/form`               | Form；F 包                                    |
| M043 | RequiredAsterisk          | `@atlaskit/form`               | Form；F 包                                    |
| M044 | ValidMessage              | `@atlaskit/form`               | Form；F 包                                    |
| M045 | Heading                   | `@atlaskit/heading`            | Heading；D 包                                 |
| M046 | HeadingContextProvider    | `@atlaskit/heading`            | Heading；D 包                                 |
| M047 | Icon                      | `@atlaskit/icon`               | Icon；D 包                                    |
| M048 | IconTile                  | `@atlaskit/icon`               | Icon 族；与官网 Tile／Icon tile 分别核对      |
| M049 | Image                     | `@atlaskit/image`              | Image；D 包                                   |
| M050 | InlineEdit                | `@atlaskit/inline-edit`        | Inline edit；F 包                             |
| M051 | InlineEditableTextfield   | `@atlaskit/inline-edit`        | Inline edit；F 包                             |
| M052 | InlineMessage             | `@atlaskit/inline-message`     | Inline message；S 包                          |
| M053 | Link                      | `@atlaskit/link`               | Link；A 包                                    |
| M054 | AtlassianIcon             | `@atlaskit/logo`               | 品牌专属不采用；保留 OpenDesign／真实软件标识 |
| M055 | Lozenge                   | `@atlaskit/lozenge`            | Lozenge；S 包                                 |
| M056 | LozengeDropdownTrigger    | `@atlaskit/lozenge`            | Lozenge；S 包                                 |
| M057 | ButtonItem                | `@atlaskit/menu`               | Menu；N 包                                    |
| M058 | CustomItem                | `@atlaskit/menu`               | Menu；N 包                                    |
| M059 | HeadingItem               | `@atlaskit/menu`               | Menu；N 包                                    |
| M060 | LinkItem                  | `@atlaskit/menu`               | Menu；N 包                                    |
| M061 | MenuGroup                 | `@atlaskit/menu`               | Menu；N 包                                    |
| M062 | Section                   | `@atlaskit/menu`               | Menu；N 包                                    |
| M063 | SkeletonHeadingItem       | `@atlaskit/menu`               | Menu；N 包                                    |
| M064 | SkeletonItem              | `@atlaskit/menu`               | Menu；N 包                                    |
| M065 | CloseButton               | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M066 | Modal                     | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M067 | ModalBody                 | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M068 | ModalFooter               | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M069 | ModalHeader               | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M070 | ModalTitle                | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M071 | ModalTransition           | `@atlaskit/modal-dialog`       | Modal dialog；L 包                            |
| M072 | ExitingPersistence        | `@atlaskit/motion`             | Motion；P 包                                  |
| M073 | Motion                    | `@atlaskit/motion`             | Motion；P 包                                  |
| M074 | StaggeredEntrance         | `@atlaskit/motion`             | Motion；P 包                                  |
| M075 | PageHeader                | `@atlaskit/page-header`        | Page header；N 包                             |
| M076 | Pagination                | `@atlaskit/pagination`         | Pagination；N 包                              |
| M077 | Popper                    | `@atlaskit/popper`             | Popper；L 包                                  |
| M078 | Popup                     | `@atlaskit/popup`              | Popup；L 包                                   |
| M079 | Portal                    | `@atlaskit/portal`             | Portal；L 包                                  |
| M080 | Anchor                    | `@atlaskit/primitives`         | Overview；P 包                                |
| M081 | Bleed                     | `@atlaskit/primitives`         | Overview；P 包                                |
| M082 | Box                       | `@atlaskit/primitives`         | Overview；P 包                                |
| M083 | Flex                      | `@atlaskit/primitives`         | Overview；P 包                                |
| M084 | Focusable                 | `@atlaskit/primitives`         | Overview；P 包                                |
| M085 | Grid                      | `@atlaskit/primitives`         | Overview；P 包                                |
| M086 | Inline                    | `@atlaskit/primitives`         | Overview；P 包                                |
| M087 | MetricText                | `@atlaskit/primitives`         | Overview；P 包                                |
| M088 | Pressable                 | `@atlaskit/primitives`         | Overview；P 包                                |
| M089 | Stack                     | `@atlaskit/primitives`         | Overview；P 包                                |
| M090 | Text                      | `@atlaskit/primitives`         | Overview；P 包                                |
| M091 | ProgressBar               | `@atlaskit/progress-bar`       | Progress bar；S 包                            |
| M092 | SuccessProgressBar        | `@atlaskit/progress-bar`       | Progress bar；S 包                            |
| M093 | TransparentProgressBar    | `@atlaskit/progress-bar`       | Progress bar；S 包                            |
| M094 | ProgressIndicator         | `@atlaskit/progress-indicator` | Progress indicator；N 包                      |
| M095 | ProgressTracker           | `@atlaskit/progress-tracker`   | Progress tracker；N 包                        |
| M096 | Radio                     | `@atlaskit/radio`              | Radio；F 包                                   |
| M097 | RadioGroup                | `@atlaskit/radio`              | Radio；F 包                                   |
| M098 | Range                     | `@atlaskit/range`              | Range；F 包                                   |
| M099 | SectionMessage            | `@atlaskit/section-message`    | Section message；S 包                         |
| M100 | AsyncSelect               | `@atlaskit/select`             | Select；F 包                                  |
| M101 | CheckboxSelect            | `@atlaskit/select`             | Select；F 包                                  |
| M102 | CountrySelect             | `@atlaskit/select`             | Select；F 包                                  |
| M103 | CreatableSelect           | `@atlaskit/select`             | Select；F 包                                  |
| M104 | PopupSelect               | `@atlaskit/select`             | Select；F 包                                  |
| M105 | RadioSelect               | `@atlaskit/select`             | Select；F 包                                  |
| M106 | Select                    | `@atlaskit/select`             | Select；F 包                                  |
| M107 | Skeleton                  | `@atlaskit/skeleton`           | Skeleton；S 包                                |
| M108 | Spinner                   | `@atlaskit/spinner`            | Spinner；S 包                                 |
| M109 | Tabs                      | `@atlaskit/tabs`               | Tabs；N 包                                    |
| M110 | AvatarTag                 | `@atlaskit/tag`                | Tag；D 包                                     |
| M111 | RemovableTag              | `@atlaskit/tag`                | Tag；D 包                                     |
| M112 | SimpleTag                 | `@atlaskit/tag`                | Tag；D 包                                     |
| M113 | Tag                       | `@atlaskit/tag`                | Tag；D 包                                     |
| M114 | TagGroup                  | `@atlaskit/tag-group`          | Tag group；D 包                               |
| M115 | Textarea                  | `@atlaskit/textarea`           | Text area；F 包                               |
| M116 | TextField                 | `@atlaskit/textfield`          | Text field；F 包                              |
| M117 | Toggle                    | `@atlaskit/toggle`             | Toggle；F 包                                  |
| M118 | Tooltip                   | `@atlaskit/tooltip`            | Tooltip；L 包                                 |
| M119 | VisuallyHidden            | `@atlaskit/visually-hidden`    | Visually hidden；P 包                         |

## 8. Rovo UI：11 个公开条目

Rovo 入口及下列公开子项作为相邻 AI 参考来源纳入，不等同核心 ADS 组件或新增业务能力。规范状态＝审阅稿；适用项的本地视觉映射／验证＝未完成；未见明确 badge 的项目阶段不推断 GA。AI 界面保持 assistant-ui，采用边界以主 Spec 第 10.1 节为准。逐项评估后允许记录“原则采用／仅视觉映射／不适用及原因”，不以复刻全部 Rovo 控件或改变 assistant-ui 流程作为完成标准；品牌特有身份保留记录但不迁入。

| ID  | 官方条目                                                                                | 本项目采用决定                                                         |
| --- | --------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| R01 | [About Rovo UI](https://atlassian.design/rovo-ui/about-rovo-ui)                         | AI 与当前流程集成；表现强度有依据，保持操作响应与一致性                |
| R02 | [AI interaction guidelines](https://atlassian.design/rovo-ui/ai-interaction-guidelines) | 用户主动权、过程与结果可见、可适应输入输出、协作与责任执行             |
| R03 | [Color](https://atlassian.design/rovo-ui/color)                                         | 了解生成／活跃的语义；Rovo 品牌调色不作为 OpenDesign 全局品牌          |
| R04 | [Elevation](https://atlassian.design/rovo-ui/elevation)                                 | 一般使用核心 ADS 层级，专属 overlay 不直接复制                         |
| R05 | [Motion](https://atlassian.design/rovo-ui/motion)                                       | 生成、等待与完成可理解；尊重 reduced-motion，不伪造过程                |
| R06 | [Voice and tone](https://atlassian.design/rovo-ui/voice-and-tone)                       | 区分事实／推断／不确定性，用工程场景可理解的中文                       |
| R07 | [Button](https://atlassian.design/rovo-ui/button)                                       | AI 入口有明确动作和名称；是否需要特殊变体依据实际功能，不泛化装饰      |
| R08 | [Generative border](https://atlassian.design/rovo-ui/generative-border)                 | 纳入适用性规则；仅真实生成且确有帮助时考虑，不默认所有 AI 区域渐变发光 |
| R09 | [Icon](https://atlassian.design/rovo-ui/icon)                                           | AI 动作可辨；不直接使用 Rovo 商标替代 OpenDesign                       |
| R10 | [Illustration](https://atlassian.design/rovo-ui/illustration)                           | 保留使用场景、主题及替代规则，专属品牌插画不复制                       |
| R11 | [Skills tag](https://atlassian.design/rovo-ui/skills-tag)                               | 当前技能引用按真实包身份呈现；采用识别和交互原则，不凭名称混同所有标签 |

AI interaction guidelines 的主题进一步映射：主动帮助须可忽略／关闭；保持当前工作流；输入输出按任务适应；过程与结果可见；集体知识必须有实际来源；人／Agent 协作身份清楚；品牌线索不盖过功能；责任执行落实到真实审批和边界。它们是设计要求，不表示当前存在主动提醒、多模态或多人协作。

## 9. AMP 来源主题映射：29 条本项目适用性记录

依据 [AMP 官方公开页](https://atlassian.design/amp)。以下 29 行是按三大主题公开示例整理的本项目适用性记录，不是官方宣称的“29 个独立模式”目录，**不是 29 个已实现产品功能，也不是要求重做 assistant-ui 的功能清单**。官方成熟度未核实，每行继承规范＝审阅稿、实施核验＝尚未逐项核验（本轮未实施）。未来项保留规范与示例要求，只有真实业务接入才增加入口；涉及聊天时保留 assistant-ui 的 owner 与交互方式。

| ID  | 官方主题                    | 本项目采用规则                                                  | 官方阶段／依据性质       |
| --- | --------------------------- | --------------------------------------------------------------- | ------------------------ |
| A01 | Agent avatars               | 当前／未来 Agent 身份可辨；不虚构头像背后的人格或权限           | 相邻参考主题；阶段未核实 |
| A02 | Agent cards and hover cards | 身份、用途、能力与 owner；关键权限不只放 hover                  | 相邻参考主题；阶段未核实 |
| A03 | Page-history attribution    | 有权威操作历史后再展示归因；模型文本不是历史证据                | 相邻参考主题；阶段未核实 |
| A04 | Live-edit attribution       | 未来真实实时编辑接入；没有此能力不显示假光标                    | 相邻参考主题；阶段未核实 |
| A05 | Avatar groups               | 多参与者／Agent 信息与完整名单可达                              | 相邻参考主题；阶段未核实 |
| A06 | Telepointers                | 未来协作专用；非颜色区分与可关闭跟随                            | 相邻参考主题；阶段未核实 |
| A07 | Insertion points            | 未来编辑辅助明确插入位置与采纳动作                              | 相邻参考主题；阶段未核实 |
| A08 | Engagement                  | 可控地发起／结束协作，避免主动帮助干扰当前任务                  | 相邻参考主题；阶段未核实 |
| A09 | Local session sync          | 只在实际 session 同步 contract 存在时展示，不能造第二份权威状态 | 相邻参考主题；阶段未核实 |
| A10 | Real-time editing           | 未来真实协作、并发冲突与归因；当前不新增入口                    | 相邻参考主题；阶段未核实 |
| A11 | Work assignment             | 子智能体委派按实际 Task／run 归属呈现，不新增假任务中心         | 相邻参考主题；阶段未核实 |
| A12 | Session status              | 运行、等待、取消、完成、失败均以实际 owner 为准                 | 相邻参考主题；阶段未核实 |
| A13 | Agents in workflow columns  | 未来看板模式；当前无看板不实现装饰壳                            | 相邻参考主题；阶段未核实 |
| A14 | Bounded agent autonomy      | 用户控制、审批与真实权限边界；不以视觉开关扩权                  | 相邻参考主题；阶段未核实 |
| A15 | Context sharing             | 明确实际发送的资料、引用和数据传输，遵循既有能力                | 相邻参考主题；阶段未核实 |
| A16 | Starting coding agents      | 作为官方领域例子保留；OpenDesign 当前以实际工程任务入口对应     | 相邻参考主题；阶段未核实 |
| A17 | Sending video to agents     | 未来能力与隐私／数据传输规范；无真实视频支持不显示              | 相邻参考主题；阶段未核实 |
| A18 | Mentions                    | 现有真实插件／技能／资料引用按各自触发与身份规则，不等同多人 @  | 相邻参考主题；阶段未核实 |
| A19 | Comments                    | 未来异步协作内容、作者、时刻与线程；当前无评论不新增            | 相邻参考主题；阶段未核实 |
| A20 | Chat                        | 保留 assistant-ui 唯一 runtime、消息、输入、工具与审批 owner    | 相邻参考主题；阶段未核实 |
| A21 | Multimodal input            | 按实际模型及附件支持呈现；不宣称所有模型支持所有输入            | 相邻参考主题；阶段未核实 |
| A22 | Video                       | 未来媒体播放、字幕、替代和权限；不新增假功能                    | 相邻参考主题；阶段未核实 |
| A23 | Agent access: app           | 权限由真实软件／connector／平台拥有，UI 不推断                  | 相邻参考主题；阶段未核实 |
| A24 | Agent access: space         | 未来协作空间能力；当前项目不冒充 Atlassian space                | 相邻参考主题；阶段未核实 |
| A25 | Agent access: account       | 当前实际账户／凭证 owner；不增加假账户设置                      | 相邻参考主题；阶段未核实 |
| A26 | Space instructions          | 未来有权威上下文入口后采用；不复制 Teamwork Graph               | 相邻参考主题；阶段未核实 |
| A27 | Activity audit              | 工具、审批、来源与结果可审查；以实际记录为证据                  | 相邻参考主题；阶段未核实 |
| A28 | Chat security               | 安全边界表示、敏感信息、上下文范围与附件传输说明                | 相邻参考主题；阶段未核实 |
| A29 | Chat policies               | 真实 policy 和 gate 的解释与反馈；没有 policy 不虚构管理界面    | 相邻参考主题；阶段未核实 |

同时纳入四种工作模式（single player、delegation、paired collaboration、multiplayer）及六项信念作为设计检查：Agent 增多、保持工作流、多供应商、人类控制与责任、规模化协作、同步与异步衔接。当前以单人＋委派为实际语境，其他模式仅登记未来采用条件；不因官方展示了 Teamwork Graph 就要求改造产品范围。

## 10. Get started、工具与发布治理（不同来源分别登记）

每行继承规范状态＝审阅稿、实施核验＝尚未逐项核验（本轮未实施）；工具是否实际采用按源码和配置核对，不由本文决定。官方发布阶段对文档入口不适用，对工具采用其对应组件记录；无标注时保持未核实。与第 5～6 节工具入口重复的项目不重复统计为新组件。

| ID  | 官方入口／资源                                                                                                  | 本项目决定                                                                                                          |
| --- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| G01 | Get started：[Get started](https://atlassian.design/get-started)                                                | 完整系统导览，作为设计／开发／内容／AI 使用入口                                                                     |
| G02 | Get started：[About the design system](https://atlassian.design/get-started/about-atlassian-design-system)      | 系统原则与采用方式，不能等同 shadcn 安装指南                                                                        |
| G03 | Get started：[Design](https://atlassian.design/get-started/design)                                              | 保留布局 A 和真实内容，规范与设计稿可追溯                                                                           |
| G04 | Get started：[Design: Atlassians](https://atlassian.design/get-started/design/atlassians)                       | 内部资源记录为受限，不冒充已获取                                                                                    |
| G05 | Get started：[Design: Marketplace partners](https://atlassian.design/get-started/design/marketplace-partners)   | 可公开资源可参考；OpenDesign 不因此变成 Forge app                                                                   |
| G06 | Get started：[Develop](https://atlassian.design/get-started/develop)                                            | 开发原则映射现有 Next／Tailwind／Base UI                                                                            |
| G07 | Get started：[Develop: Atlassians](https://atlassian.design/get-started/develop/atlassians)                     | 内部平台和构建步骤不照搬                                                                                            |
| G08 | Get started：[Develop: Marketplace partners](https://atlassian.design/get-started/develop/marketplace-partners) | Forge／UI Kit 是该生态方案，不替换现有桌面栈                                                                        |
| G09 | Get started：[Composing code](https://atlassian.design/get-started/develop/composition)                         | 复用 → 支持的定制 → primitives → tokens；映射现有官方 owner                                                         |
| G10 | Get started：[With AI](https://atlassian.design/get-started/with-ai)                                            | 官方 CLI／MCP 可作研究与检查工具，未安装即不声称可用                                                                |
| G11 | Get started：[Content design](https://atlassian.design/get-started/content-design)                              | Foundation、组件文案和中文术语共同审阅                                                                              |
| G12 | Tools：[Tools](https://atlassian.design/tools)                                                                  | 工具采用独立评估，不随视觉规范自动加入依赖                                                                          |
| G13 | Get started：[Figma libraries](https://atlassian.design/get-started/design/figma-libraries)                     | 公共页面正文未能读取；部分内部资源受限，标记未核实，不用它证明字体授权                                              |
| G14 | Tools（组件工具条目另列）：App provider                                                                         | 已登记 Components App provider 条目；保留唯一 next-themes，不新增平行主题状态                                       |
| G15 | Tools（组件工具条目另列）：ESLint／Stylelint／UI Styling Standard                                               | 逐规则映射适配；Atlassian 工具链专用约束不直接套用                                                                  |
| G16 | Tools（组件工具条目另列）：Storybook addon                                                                      | 记录多主题预览目标；优先复用现有能力，未决定安装 Storybook                                                          |
| G17 | With AI：ADS CLI／MCP                                                                                           | 按官方 With AI 页面公开资源核对，不自动运行迁移或写代码                                                             |
| G18 | With AI：Atlassian private skills                                                                               | 官方列为 private 的技能不可宣称已安装／已学习；公开指南与本项目 skill 分别标注来源，不能当作已取得私有 skill 的证据 |
| G19 | Release phases：[Release phases](https://atlassian.design/release-phases)                                       | Early Access／Beta／GA／Caution／Deprecated 与本地状态分别记录                                                      |
| G20 | News／Changelog／Contact：官方 changelog／news／contact                                                         | 更新和支持通道；涉及当前采用项才进入本地变更评估，不复制营销博客为规范                                              |

官方 With AI 页面列出的 private skills 包括 atlassian-design-system、atlassian-content-system、ui-styling-standard、frontend-tech-stack、add-frontend-offering、afm-platform-offerings、a11y-foundation、design-md、motion-animation。本条仅记录访问限制，不将其加入本仓库的可调用 skill 列表。

## 11. 2026-11-03 源码盘点线索与待复核缺口

下表是此前 2026-11-03 只读盘点留下的源码线索，不是本轮新运行的产品测试。原盘点未记录精确 Git tree／worktree patch 标识，不能补填当前 HEAD 冒充当时快照；文件数量、调用和缺口均只描述当时观察，实施前必须重新核对 owner、revision 与 dirty 范围。它们不能作为当前成熟度的充分证据，更不能覆盖既有 worktree。

| 当前证据                                                                                                                                                  | 能证明什么                                        | 不能证明什么                           |
| --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------- | -------------------------------------- |
| [components.json](../../../apps/desktop/components.json)、[package.json](../../../apps/desktop/package.json)                                              | 当前 shadcn base-nova、Base UI／assistant-ui 依赖 | 已经使用 Atlaskit 或完成 ADS 映射      |
| [ui](../../../apps/desktop/src/components/ui) 中 36 个 TSX 文件                                                                                           | 基础控件、弹层和布局 owner 存在                   | 36 个独立 ADS 组件或全部可用状态已验收 |
| [DocumentTable](../../../apps/desktop/src/components/knowledge/detail/document-table.tsx)、[Table](../../../apps/desktop/src/components/ui/table.tsx)     | 现有文档产品表与普通 table 基础                   | 通用 DynamicTable／TableTree 已完成    |
| [workspace-thread-tree](../../../apps/desktop/src/components/chat/workspace-thread-tree.tsx)                                                              | 当前项目／会话树组合                              | 树表组件已实现                         |
| [Toast](../../../apps/desktop/src/components/ui/toast.tsx)                                                                                                | 当前已有 top-center 宿主                          | 已符合本 Spec 全部反馈调度与无障碍要求 |
| [Avatar](../../../apps/desktop/src/components/ui/avatar.tsx)、[attachment](../../../apps/desktop/src/components/assistant-ui/elements/attachment.aui.tsx) | 头像基础当前用于附件预览                          | 已有通用参与者／Agent AvatarGroup      |
| [ScrollArea](../../../apps/desktop/src/components/ui/scroll-area.tsx)                                                                                     | 基础文件存在，盘点未见业务调用                    | 已接通可复用滚动视图                   |
| [MyAssistant](../../../apps/desktop/src/components/MyAssistant.tsx) 与官方 Elements                                                                       | 当前单一 runtime 及聊天、工具、推理、审批呈现     | 已实现 Rovo UI 或 AMP 全模式           |

在该次盘点中，Calendar／DatePicker、InlineEdit、SplitButton、通用 FilterButton、Metric、步骤进度和 TableTree 未发现完整可复用组件，列入待复核缺口。业务筛选／分页／空态和状态 badge 现有组合，后续须对照统一模板迁移，不把“未发现某文件名”当成所有业务能力不存在的证明。

## 12. 项目扩展与采用例外登记

**ADAPT-06（已确认）：通用图标采用 Lucide，图标规范参考 ADS。** 资源选型已定，不再作为待选项；图标的选用与语义、单一／多用途、尺寸和间距、颜色、状态、可访问名称及 icon-only 按钮按 ADS Iconography／Icon Usage／Icon button 公开指南映射；Lucide 的依赖更新、目录和弃用维护遵循仓库治理，不声称已获取 Atlassian 内部 contribution 指南。保留真实品牌资产；不声称 Lucide 是 ADS 官方字形。

**官方优先规则（已确认）：** 前端细节先查官方 Foundation／Usage／Accessibility，再核对示例和有版本依据的实现。明确区分官方要求、推荐、示例和实验分支。反馈位置、图标资源及 assistant-ui 的局部差异不扩展为放弃其他准则；没有依据的固定数量、周期或行为不自行写成默认，也不让用户重复选择官方已有规则。

**ADAPT-05（已确认）：AI UI 保持 assistant-ui；ADS 只作适度视觉映射。** 运行与交互 contract 优先于视觉贴合；不得为复刻 Rovo／AMP 重排消息和工具、改变输入／停止／滚动／审批流程。字体、颜色、间距等 token 通过现有样式入口协调，影响机制的变化单独审阅。具体采用边界与正误例见主 Spec 第 10.1 节；后续长期规范同步保留该决定。

| ID       | 扩展／例外                   | 原因与范围                                                 | 状态／复核条件                                             |
| -------- | ---------------------------- | ---------------------------------------------------------- | ---------------------------------------------------------- |
| ADAPT-01 | 反馈 top-center              | 用户明确保留中上方；其余反馈语义继续按 ADS＋主文适配       | 位置已确认；反馈机制按 ADS，版本差异和实际组合如实核对验收 |
| ADAPT-02 | 保留布局 A                   | 当前智能体工作台的导航和工作流已选定，不复制官网顶栏       | 已确认；新增模块仍通过同一导航模板                         |
| ADAPT-03 | 现有技术栈承接               | ADS 是设计依据；Base UI／assistant-ui 保持交互和状态 owner | 已确认；出现公开扩展点无法覆盖时说明缺口再决策             |
| ADAPT-04 | OpenDesign／工程软件品牌资产 | ADS 的品牌资产不替换真实产品身份                           | 仓库品牌约束；新增资源核对许可，不是待选的品牌替换         |
| EXT-01   | 项目／会话树                 | 当前产品组合，遵循 N 包和 Workspace 业务契约               | 当前组合存在；ADS 符合性未完成                             |
| EXT-02   | 知识库来源／处理／原文／分块 | 当前实际内容和流程，遵循 D／F／S 包                        | 当前组合存在；状态 owner 不迁移                            |
| EXT-03   | 插件／技能／连接／权限       | 区分多个真实状态，遵循 D／F／S 包                          | 当前组合存在；不复制 marketplace 生态的假入口              |
| EXT-04   | Agent 运行／子智能体／审批   | 保留 runtime 及真实 gate，遵循 S／L 包和 AI 模式           | 当前组合存在；不宣称所有 AMP 模式可用                      |
| EXT-05   | 工程结果、单位与证据         | 区分推断、文献与软件返回，遵循 D 包                        | 原则审阅稿；按实际能力接入，不制造证据                     |

## 13. 逐项完成门槛与防遗漏机制

每行需完成以下全部步骤，才能从“纳入”提升为“可复用且已验证”：

1. 官方来源、阶段与版本／快照可追溯；别名、受限或弃用明确。
2. 用途与选择、结构、尺寸／变体／密度、适用状态、内容、交互与可访问性、主题与缩放、token 映射、正误样例齐全。
3. 若采用：真实 owner 源码与调用方明确，有独立状态样例和有意义检查；如只做组件未接业务，保持“已实现但未接通”。
4. 暂未进入业务的适用基础组件同样在第二步完成规范、可复用源码和状态验证，登记为“已实现但未接通”；实现未完成则阻止第二步宣称完成。仅非基础组件的未来业务模式才按真实能力保留规范、缺口与触发条件，不把未实现改成“不适用”。
5. 若不采用：记录是品牌专属、受限、旧包弃用或工具链不适合，保留替代与重新评估条件。
6. Light／Dark、长中文、键盘／读屏、缩放、减少动效和关键失败情形按验收包验证；真实 Tauri 与浏览器 fixture 分别报告。
7. 修改长期规范及引用，迁移／登记旧用法，并按仓库文档门禁检查。

本次已建立公开快照的逐项登记，不宣称所有官网子页正文已逐句审计。实施计划要按条目核实具体 Usage／Code／a11y／Changelog；发现额外公开项即加入差异清单和对应族，不能因未在 2026-11-03 快照中而绕开系统。依赖升级、相关官方发布／弃用或新功能接入时复核来源与覆盖，不另设周期。

当前没有因这份 Spec 完成任何产品 ADS 实现，暂未使用的组件也不例外。先前可浏览原型已作废，不再作为设计基准、实现依据、生产状态或验证证据。
