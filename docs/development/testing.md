# 测试

知识检索重构的原生契约有两项独立证据。API Server 的 `tests/compatibility/knowledge/test_qdrant_query_contract.py` 使用 `RUN_KNOWLEDGE_QDRANT_LIVE=1` 和 `KNOWLEDGE_TEST_QDRANT_URL` 指向临时 Qdrant 1.20 服务，检验中文全文、分库 IDF、混合融合、分组与分页。Agent Server 的 `tests/integration/agent/test_knowledge_native_contract.py` 验证原生 `task` 的关联与结构化回传；显式设置 `RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS=1` 后追加真实 Luna 合成工具与原生输出探针。临时 Qdrant v1.20.0 通过查询探针，Luna 通过工具与 `ProviderStrategy` 共用探针，原生任务夹具通过 `ToolStrategy` 回传探针。两项都用合成数据，和实际资料端到端验收分别记录。

## 通用协作 V2 验收

从 `apps/backend` 执行 `uv run --frozen pytest -q`。定向回归使用 `tests/agent/test_collaboration_*.py`、`tests/integration/agent/test_collaboration_*.py`、知识交付和双进程启动测试。Desktop 单独执行 Jest、类型检查、静态构建、`pnpm run test:e2e`、官方审批兼容、生成契约检查和 `pnpm run test:native:agent-http`。浏览器固定服务不发送真实模型请求。

2026-12-01 在独立 Windows Tauri、开发 PostgreSQL 数据库及 Agent 状态目录中启动了正式 FastAPI 与 LangGraph 应用，两侧 readiness 均达到 `ready`。用该环境的测试沙箱边界完成真实 GPT-6 Luna 和标准 stdio MCP 验证。核对到完整推理项结束触发抢占，补充指令进入同一主逻辑轮一次，新的 GPT 回复采用了新指令。子审批替代保留原 Thread 和逻辑轮，迟到的旧审批返回 `409 approvalSuperseded`。MCP 共收到一次只读调用、零次旧动作和一次批准后的新动作，新工具执行有回执。原生刷新后从同一主会话重新定位子记录，在原子 Thread 续派并确认指定轮中断。现场采样记录只有 `gpt-6-luna`。

首次隔离启动使用单独的 LangGraph 配置，遗漏了 `E2B_API_KEY`，因此请求在调用模型前返回 `503 E2B_CREDENTIAL_MISSING`。日常开发由 `apps/backend/langgraph.json` 读取 `apps/backend/.env.agent`。上述隔离验收使用仓库已有的测试沙箱适配，GPT、MCP、审批和两个 HTTP 应用均实际运行。

2026-12-01 使用本机日常 Windows Tauri、PostgreSQL、Agent 状态目录及已配置的 E2B 复验。FastAPI 和 LangGraph 均就绪，新建普通验收项目后，GPT-6 Luna 在真实 E2B 对项目根目录的只读 `ls` 成功。真实 Rhino 8 的官方连接器返回空白文档状态。主会话补充指令后，原子 Thread 和逻辑轮改提 `get_document_summary`。按原 Run ID 提交旧 `get_selected_objects_info` 审批返回 `409 approvalSuperseded`。旧调用零次准入，新调用一次准入并通过原生审批卡返回成功结果。两个只读工具的临时审批偏好已经恢复，未更改 Rhino 文档。刷新后恢复同一子会话，在原 Thread 续派并确认指定轮中断。根轮另有完整推理项、唯一补充指令及第二次采样后的指定答案作为同轮重判证据。主、子真实模型均为 GPT-6 Luna。

旧版会话的写入探测返回 `409 GRAPH_SCHEMA_VERSION_UNSUPPORTED`。用户随后确认已删除两条历史遗留记录。切换时核对两条记录的 Thread 读取均为 404，当前无运行中的会话，唯一标记为中断的历史会话没有后续节点或待审批项。

去除旧启用开关后，日常 Windows Tauri 沿用原 PostgreSQL、Agent 状态目录和已配置的 E2B 重启。常规启动创建新 Thread 并派遣实际使用 GPT-6 Luna 的子智能体。真实 E2B 的只读 `ls` 成功。旧 Rhino 只读提议晚到审批返回 `409 approvalSuperseded`，原子逻辑轮内旧调用零次准入、新调用一次准入并返回成功结果。原主轮的补充指令只进入一次。另一轮在完整推理项之后重新采样，返回补充指令指定的正文。验收期间临时变更的两个 Rhino 工具审批偏好已恢复。

## 知识库重构验收

2026-11-22 在同一 Windows 开发环境，从 OpenDesign 的原生文件选择器上传三份指定 PDF。胶合木手册、GB 55001-2021 和 GB 55002-2021 均通过实际 MinerU、Model Studio、PostgreSQL 和 Qdrant 1.20.0 发布。手册遇到 MinerU `ref_text` 后保存了解析归档。补齐参考文献块映射并从桌面重试时复用该归档，另外两份首次发布成功。验收数据使用独立的开发 PostgreSQL 数据库和 Qdrant 实例。旧开发 Qdrant 的十个知识集合逐个精确计数为零后删除。

原生检索诊断以 GB 55001-2021 表 2.2.2-1 为例，召回 200 ms，服务端总耗时 946 ms。实际 Windows WebView 中看到子任务运行到完成的同条状态，侧栏显示证据，点击其引用打开指定修订的 PDF 第 13 页。重启 Desktop 后从服务端恢复该任务及引用。运行中重新进入同一会话，三个既有任务 ID 恢复。浏览器专项 21 通过、2 失败，两项失败分别涉及通知堆叠及计时。任务状态位置、实时工具和恢复相关修正后，重跑对应浏览器用例全部 6 项通过。

后续在 OpenDesign 中选用 GPT-6 Luna 作为主聊天模型，单题核实表 2.2.2-1 的 50 年，整轮耗时 1 分 31 秒，含一次委派失败及重试。三份资料首次并行取证耗时 3 分 35 秒，报告了确定场地类别需要的现场输入，以及当时缺失的图 3.4 原图证据。实际 WebView 中主聊天三条任务状态均位于工作活动，和普通工具组同级。选中仍在运行的子任务，侧栏显示含 `search_lexical`、`search_hybrid` 和 `locate_evidence` 的工具组。

首次并行取证后补齐无图注图块的切分和索引。原手册从文件列表重新处理，PostgreSQL 记录同一个原件修订对应两次发布的处理修订。在新 Qdrant 投影按第 41 页和图片类型查得无正文的图块。GPT-6 Luna 实机任务回读图 3.4，首条任务状态约 6.0 秒，子任务交付约 36.9 秒，主聊天结算约 43.4 秒。新引用打开第 41 页图块区域。先前会话的引用仍打开旧处理修订的第 41 页。

修正后联合复核用时 4 分 31 秒，首条任务状态约 5.6 秒，首个联合取证包约 171 秒。主聊天返回三份原件第 13、18、40、41 页的取证结果，保留实测波速和覆盖层厚度缺口，并区分图 3.4 原标注和图示判读。侧栏在任务结束前已显示工具。

### GPT-6 Luna 单题复核与取证耗时

从 Windows OpenDesign 再次经原生选择器上传并发布三份原件。主聊天实机选择 GPT-6 Luna，知识子智能体和候选判断使用 GPT-6 Luna `high`。以下页码为 PDF 物理页。通过侧栏原生引用打开对应修订和区域，逐项用原件及模型实际回传交叉核对。

| 资料 | 核对结果 |
| --- | --- |
| 胶合木手册，18 页表 2.12 | 环境 2 的层积及宽度方向列有三种胶粘剂，长度方向增加三聚氰胺树脂。子任务分列返回完整名称及 GB/T 37315 表下注条件。 |
| 胶合木手册，18–19 页 §2.4，19 页表 2.13 | 跨页读取能保留抽样段落指向表 2.12、18 页实际胶粘剂表及 19 页实际抽样表三处证据。报告为手册内部交叉引用矛盾，抽样表的定位同时覆盖第 20 页续行。 |
| 胶合木手册，41 页图 3.4 | MinerU 只定位了图像区域，原件图题在裁剪框下方。补上同版整页预览后，单题及联合任务都读到「梁与支座的连接（图片由 APA 提供）」，原生引用仍跳到图块。核对「正确连接」「错误连接」和图中 13 mm 标注，单题额外将「锚栓」转录为「错栓」，人工按原页纠正。 |
| GB 55001-2021，13 页表 2.2.2-1 | 表号和设计工作年限的换写均命中「普通房屋和构筑物」50 年，保留第 2.2.2 条的最低要求。原件印刷第 3 页。 |
| GB 55001-2021，31 页 §4.5.4 | 首次单题回传了数值，但混淆正文与条文说明的来源。随后对照 24 页第 4 章、30 页第 4.5 节及相邻正文，复核属于第 4 章「结构作用」的雪荷载与覆冰荷载部分。积雪滑落不受阻挡且坡度不小于 60°时系数为 0，可打开原件印刷第 21 页。 |
| GB 55002-2021，17–18 页表 3.1.2，18 页 §3.1.3 | 分别打开主表与续表。四类地段为有利、一般、不利、危险。场地类别按剪切波速及覆盖层厚度划分，方案无现场资料时保留缺口。 |
| GB 55002-2021，39–40 页 §5.6 | 联合任务分别打开两页，返回第 5.6.1 条跨页要求及第 5.6.3 条斜撑、屋面支撑和椽檩搭接的构造要求。 |

耗时从发送或服务端 Run 接收开始。以 WebView 记录首条状态与交付，在离开页面的样本用同一个 Run 内的服务端时戳补齐。

| 样本 | 首条状态（秒） | 首个取证包（秒） | 主任务结束（秒） |
| --- | ---: | ---: | ---: |
| 调整前，设计工作年限 | 6.1 | 154.7 | 341.8 |
| 调整后，设计工作年限 | 5.6 | 83.5 | 92.7 |
| 调整后，胶粘剂表单题 | 4.5 | 50.8 | 57.0 |
| 调整后，积雪单题初答 | 5.1 | 120.8 | 127.3 |
| 调整后，三份原件四项取证 | 4.5 | 167.3 | 343.6 |
| 三份资料分三路并行，后续追查图题 | 14.0 | 97.7 | 392.6 |
| 同版整页回读，图 3.4 单题 | 8.6 | 151.0 | 178.7 |
| 同版整页回读，三份资料联合 | 6.7 | 135.0 | 297.6 |
| 核验章节来源后，积雪单题复跑 | 6.1 | 135.8 | 141.5 |

联合复核首包已包含三份原件的事实及可打开的引用，并保留现场勘察数据缺口。后续定向任务补充木结构跨页和正确连接图示。单题和联合调查以不同任务单独记录。相同题意的样本在提示词和委派拆分上仍有差异，当前样本用于定位等待来源和建立观测基线，生产 p95 与验收阈值仍需要同条件重复采样。

对照首包约 171 秒的旧联合 Run，子任务自身耗时 162.7 秒。其中 9 个调查模型回合合计约 125.7 秒，工具与图调度约 35 秒，最终证据校验约 2 秒。模型单轮输入从约 3.7 千增长到 6.2 万 token，累计约 30.5 万 token。8 次 BM25 工具消息约 102 KB，其中 62 个候选携带约 31 KB 来源位置数据。Qdrant 与向量化的独立探针见下表。Luna 候选判断和精读占用工具阶段的一部分，并行阶段会重叠。

最终积雪题复跑从子任务开始 10.4 秒得到首候选，128.2 秒完成子任务。11 次调查模型调用累计 89.3 秒，6 次候选判断累计 39.3 秒，4 次精读累计 8.1 秒，14 次 Qdrant 请求累计 0.91 秒，1 次向量化 0.20 秒，最终校验 1.08 秒。累计分项包含并行调用，不能直接相加为墙钟耗时。复跑正确引用正文及相邻章节，原生 WebView 可打开第 31 页区域。

参考 RAGFlow 分离候选片段与原文精读的做法，搜索工具只向模型回传候选内容、去重后的位置标签和精读标识。精读重新取得原文区域。主任务收到已核验引用即可使用桌面原页入口，并只为仍可解决的待证事项追加委派。任务服务记录不含查询与原文的 `knowledge_task_timing` 聚合计数，模型、候选判断、向量化、Qdrant 和精读阶段的并行计时按累计调用耗时解释。[RAGFlow 候选片段实现](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L224)

三份资料联合题在相同 Windows 实机和 GPT-6 Luna 配置下连续复测。旧成功样本首包 135.0 秒、整轮 297.6 秒。最终实现两轮首包分别为 59.1、53.3 秒，整轮分别为 74.9、81.5 秒。两轮各一次委派和一次读图，调查模型分别调用 3、2 次。模型从同版整页核对图题和上下文，并从重叠的图块局部读到 13 mm、「锚栓」和「开裂」。侧栏的区域引用打开 GB 55001 第 13 页、GB 55002 第 40 和 18 页、手册第 41 页。原件第 39 页是 §5.6 的起始页，本题选取的 §5.6.3 第 2 款位于第 40 页。复测期间资料曾批量停用，有一轮证据在交付前因发布状态变化退出，另一轮在停用窗口内无命中，这两轮未计入成功样本。[RAGFlow 锚点精读](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_list_chunks.go#L241) · [RAGFlow 收尾路径](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L582)

#### 任务 15 其余原题复跑

从既有 Run 取回 A1–A6、M1 和 M2 的原始提示，用 OpenDesign Windows 原生传输发起新 Run。主模型为 GPT-6 Luna `medium`，知识子智能体为 GPT-6 Luna `high`。对照两侧都用服务端时间，从 Run 创建到第一个知识任务终态和主 Run 终态，单位为秒。以侧栏引用打开各题原件并核对页码、修订、区域和答案。

| 题目 | 旧首包 / 整轮 | 复跑首包 / 整轮 | 原文及物理页 |
| --- | ---: | ---: | --- |
| A1 年限原文 | 153.7 / 341.8 | 31.2 / 35.8 | GB 55001 第 13 页表 2.2.2-1，普通房屋和构筑物 50 年。 |
| A2 积雪条款原文 | 119.9 / 126.5 | 20.5 / 25.3 | GB 55001 第 31 页，滑落不受阻挡且坡度不小于 60°时系数为 0。 |
| A3 表格分列与表注 | 50.7 / 57.0 | 35.8 / 47.6 | 手册第 18 页，两列表头及三种、四种胶粘剂，保留 GB/T 37315 的表注条件。 |
| A4 年限措辞 | 82.5 / 91.7 | 27.9 / 33.6 | GB 55001 第 13 页，保留「普通房屋和构筑物」完整表述。 |
| A5 原图及整页 | 150.0 / 177.5 | 76.0 / 98.3 | 手册第 41 页图 3.4，核对图题、13 mm、「开裂」「锚栓」与遮挡限制。 |
| A6 条文所属节 | 134.4 / 140.3 | 40.7 / 46.2 | GB 55001 第 30 页「4.5 雪荷载和覆冰荷载」、第 31 页 §4.5.4。 |
| M1 四项跨文档取证 | 166.3 / 343.6 | 141.6 / 163.2 | 手册第 18–20 页，GB 55002 第 17–18 页，GB 55001 第 30–31 页。同包保留手册内部表号冲突及四项结果。 |
| M2 无预给图页的联合取证 | 96.7 / 391.6 | 138.4 / 159.2 | GB 55001 第 13 页，GB 55002 第 18、39–40 页，手册第 41 页。保留场地分类的勘察输入缺口。 |

八道题的最终复跑各一次委派。M2 旧样本把资料分开委派并追加补查，96.7 秒是其中第一个子任务的结果。复跑的 138.4 秒首包同时包含三份资料，整轮少 232.4 秒。A2 最早的复跑读到了原文，但因系数名称被填进单位字段而丢弃结果。A3 最早的复跑因文件名缺扩展名改走额外检索，整轮 64.4 秒。M1 中间样本发生提供方重试及回传超预算，第四项通过第二次委派取回。上表使用这些题修正后的证据完整样本。

### 回归复核

Agent Server 最终全量 1236 通过、67 跳过。原生 `task` 往返断言覆盖阶段统计、已核验的引用坐标和结构化回传。

Business API 使用真实临时 PostgreSQL 跑完整测试，1145 通过、32 跳过。旧知识回归按独立文档投影、封存发布和删除清理回执重新核对。全量另查到公开 OpenAPI 允许列表漏录已上线的知识路由，以及普通 ChangeSet 登记和封存草稿放弃同时执行时的行锁死锁，已分别修正断言和所有者加锁顺序。受影响 Python 文件通过 Ruff，两个修改的 API 模块通过 mypy。

Desktop 知识库浏览器专项 23 通过，包含通知堆叠和五秒计时、知识取证、原件与任务历史。通知测试沿用 Base UI 的堆叠和暂停语义。Desktop 全量 Jest 899 通过，四处导入路径修正后相关 Jest 21 通过。类型检查和静态构建通过，全量 lint 为 0 错误、11 条现有警告。全量 Prettier 报告的 12 个文件均与分支原版本相同，本次改动文件通过格式检查。

标准 Desktop 浏览器全量为 133 通过、5 跳过、8 失败。两项通知和知识库相关用例均通过。失败涉及审批传输（2）、Composer 相邻插件和技能引用（1）、技能目录（4）及通用工具分类展示（1）。

### 已发布原件的检索排序

Agent Server 的 `tests/evals/knowledge_retrieval/test_live_rankings.py` 对本轮快照和三份原件的七道标注页题测量。设置 `KNOWLEDGE_ACCEPTANCE_SNAPSHOT` 指向受控导出的发布快照，使用 Agent Server 对应 Qdrant、Model Studio 和 Luna 环境。设置 `KNOWLEDGE_RERANK_MODEL=gte-rerank-v2` 追加显式重排。指标按新命中的已标注文档页计算，同一页的不同切块只计一次。排序耗时不含向量化，向量化 p50/p95 为 191/221 ms。

| 排序 | Precision@10 | Recall@10 | nDCG@10 | p50/p95（ms） |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0.129 | 0.857 | 0.724 | 5.2/6.0 |
| 语义 | 0.129 | 0.929 | 0.712 | 6.2/26.8 |
| RRF | 0.143 | 1.000 | 0.713 | 8.2/27.0 |
| DBSF | 0.129 | 0.857 | 0.728 | 6.9/7.7 |
| RRF 后独立 Rerank | 0.143 | 1.000 | 0.803 | 142.9/167.5 |
| RRF 后 Luna Decision | 0.100 | 0.714 | 0.605 | 5529.6/8158.4 |

RRF 的七题首个正确页位置依次为 1、2、1、3、1、6、1。图 3.4 在 BM25 和 DBSF 的前十条中漏召回，Rerank 将它从第 6 提升至第 2。Luna Decision 过滤后积雪题漏召回，本次累计 15,999 token。七题用于检索对照，主智能体逐条引用和适用条件另从取证结果验收。

### 万份文档索引容量

Agent Server 设置 `RUN_KNOWLEDGE_CAPACITY=1` 和临时的 `KNOWLEDGE_TEST_QDRANT_URL` 运行 `tests/evals/knowledge_retrieval/test_capacity.py`。容量试验使用 10,000 份匿名文档修订、26,300 个 2048 维正文点，每份通常 1 至 4 块，每 100 份有 1 份含 14 块。Windows 主机 20 个逻辑处理器、31.8 GiB RAM，Qdrant 容器内存上限 15.5 GiB。

两次索引写入实测 21.1 和 21.7 秒，首次 RRF 139 和 242 ms。第二次发布快照约 2.70 MB，全库 Qdrant 过滤约 390 KB，限定 100 份文档约 4.2 KB。全库预热后 BM25、向量和 RRF p50/p95 分别约 85/222、33/38、88/98 ms。八并发、限定 100 份时 RRF p95 586 ms，吞吐 13.2 查询/秒。另在写入 128 个未发布点时发起八次全库 RRF，p95 589 ms，返回范围保持在已发布修订。探针不测编译体量和峰值内存。

## 知识库管理与分块修订验证

MinerU 解析契约在 API Server 运行 `uv run --frozen pytest tests/unit/knowledge/test_mineru_artifact_contract.py -q`，覆盖所有支持扩展名、主要产物选择、HTML 原件片段对齐、PDF 坐标、标题层级和分段媒体归属。Windows 长路径验证走正在使用的官方批量提交接口。入库恢复和实际解析接线另由临时 PostgreSQL 的知识入库集成测试覆盖。

API `uv run --frozen python scripts/export_knowledge_openapi.py --check` 与 Desktop `pnpm run check:knowledge-contracts` 检查同源合同。分类/修订/资产 tests 位于 API `tests/unit/modules/knowledge`、`tests/integration/knowledge`，只操作临时 PostgreSQL/artifact/vector double。DDL 为 0010；开发清理工具默认 dry-run，`--execute` 只清理已核定 knowledge 数据、不备份，保护 Workspace、附件及外部原件。

文档增量删除的实存储试验在一次性 PostgreSQL 数据库及独立 Qdrant 容器中运行。为 `tests/compatibility/knowledge/test_incremental_deletion_live.py` 提供 `API_SERVER_TEST_ADMIN_URL` 和 `KNOWLEDGE_DELETION_TEST_QDRANT_URL`。历史对照组使用改动前的 checkout。当前测试也测量最后一份文档发布，并核对只写一次目标文档。合成语料固定删除最后发布的一个文档，其余文档分别为 1 份和 8 份。逻辑时延到新检索上下文确认排除目标为止，完成时延相加计算受理及后台清理，排除试验探针耗时。

| 剩余文档 | 旧版逻辑 / 完成（毫秒） | 增量逻辑 / 完成（毫秒） | 旧版 / 增量新 collection | 旧版 / 增量向量写入批次 |
| --- | --- | --- | --- | --- |
| 1 | 171.3 / 10657.8 | 103.3 / 341.6 | 1 / 0 | 1 / 0 |
| 8 | 148.9 / 21929.0 | 103.2 / 442.6 | 1 / 0 | 8 / 0 |

2026-11-12 各组合执行一次。两版均未调用嵌入服务，旧版复用了已有向量。增量链路对目标库、文档和索引代执行一次精确计数，两种规模均验证归零及剩余文档的关键词和文本向量召回。测量涵盖合成索引，生产文档和大规模负载另行验收。

Desktop `pnpm run test:e2e:knowledge` 覆盖摄取、状态、拖动、筛选、全文阅读和编辑；共享合成 fixture 不含敏感数据。知识 Jest 检查合同、目标独立、迟到响应和内容安全。Native `cargo test --test knowledge_commands` 与 knowledge unit ports 不代替真实 Windows 对话框/保存验收。

2026-11-02 核验结果按证据层分别记录：

- 官方 MinerU SDK PDF 全链路 1 项、格式与 rich-PDF 矩阵 17 项通过；实测 10 个文档化顶层类型，16 类字段变体另外由合成契约覆盖。真实当前模型摄取→修订→检索→全禁用排除的最终 live gate 1 项通过（63.90 秒）。不声称在线产出全部 16 类。
- API 最终全量在物理 claim 和两连接池删除屏障修复后为 650 passed / 16 skipped（456.14 秒）；相关并发/删除专项 9 项通过。Ruff format/check、mypy、lock 和合同漂移检查分别运行。
- Desktop 知识库 Jest 17 suites / 48 tests 通过；专项三份 Playwright 文件共 11 项通过，包括 820×620 reader、完整三页来源、七类/16 来源变体、多选/批量取消及独立操作。完整 Jest 为 120 suites / 763 tests 通过，1 项未改动的会话 layout 测试因缺 SidePanelProvider 失败。完整 Playwright 为 80 passed / 3 skipped / 5 failed，失败在未改动的 chat、composer 引用、plugin 取消安装和 deepseek reasoning 路径，不改断言规避。
- Rust 完整 `cargo test --jobs 1 -- --test-threads=1` 通过；默认 all-targets Clippy 通过。all-features Clippy 在未改动的 `src/plugins/acceptance.rs:413` 报 `read_verified` dead_code，未作范围外修复。此前并行测试线程下的插件时间限制失败不隐藏，最终单线程结果单列。
- 实际开发知识数据已直接清空并升级 0010，无备份；17 张无关表与 24 个受保护文件未变。测试只对明确归属的知识目录和专用索引操作，不动外部原件、Workspace 或附件。
- Windows Tauri MCP 已验证真实三页 PDF、原图/表格、文档信息/真实日志、分块编辑/启停/新增、带数量的多选筛选、取消/重试及应用重启恢复；临时合成库按唯一 UUID 删除并返回 deleted/404。源文件由 API-owned 合成 intake 提交，不能据此声称 OS picker 已验收。按用户要求后续不用 Computer Use；MCP 不提供 Windows OS 文件对话框控制，本轮文件选择的多选/取消、保存的成功/取消/中断仍只有 Rust port 证据；超过五段的自动推进由 API 测试覆盖，本轮也未进行长文档 Windows 联合实测。这些保留为实际原生验收缺口。

PDF.js 固定为 6.4.299，worker、CMaps、字体和 WASM 从同一安装版本复制，Apache-2.0 及各资源许可证一并保留。此版没有旧 `isEvalSupported` 选项，也不注册 PDF scripting/action handler；不为计划中的旧选项名创建兼容 shim。资源生成、版本和许可见 Desktop `public/pdfjs/SOURCES.md`。

## 主动提问与 Composer

Backend 的 `tests/agent/test_user_input_tools.py` 和 `tests/integration/agent/test_user_input_roundtrip.py` 覆盖参数、结果、混批门禁和图恢复。运行 `uv run --frozen python -m pytest -q tests/agent/test_user_input_tools.py tests/agent/test_approval_gate.py tests/agent/test_approval_resume_boundary.py tests/integration/agent/test_user_input_roundtrip.py tests/integration/agent/test_collaboration_sampling.py`，核对等待工具重新进入、权限审批与同轮消息准入。Desktop 的 `thread-assistant-indicator.test.tsx` 核对原 Composer 的两种布局及停止动作，`user-input-tool-ui.test.tsx` 覆盖显式提交、收起后草稿、跳过及组合输入期间的回车。 [后端测试](../../apps/backend/tests/integration/agent/test_user_input_roundtrip.py) · [前端测试](../../apps/desktop/src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx)

Windows 实测使用当前开发实例的项目会话和 GPT 模型。等待式检查题目、答题、原运行恢复、问答历史及同一 Composer 恢复展开后保留草稿。异步式检查问题发布后工作继续，提交留在同一个逻辑轮；只有经 checkpoint 和模型后续输出核对，才记为同轮答题通过。自动化 DOM 事件覆盖输入法组合 guard，真实系统输入法仍需手动操作验收。 [浏览器场景](../../apps/desktop/tests/e2e/user-input.spec.ts)

## 分类工具 UI 与编辑证据

Desktop 的 `tests/e2e/tool-activity.spec.ts` 覆盖 15 类展开、原审批/媒体、刷新 diff、浅深主题和窄窗口；`tool-ui/__tests__/` 使用真实官方 Runtime 验证 toolkit、只读继承和工具组状态。可在 Desktop 目录用 `pnpm exec playwright test --config playwright.responses.config.ts tests/e2e/tool-activity.spec.ts` 使用现有 Webpack 配置；`E2E_FRONTEND_PORT` 可避开日常端口，夹具 8123/8124 仍需串行独占。deterministic diff 样本不证明真实捕获。

Agent 的 `tests/integration/agent/test_file_change_roundtrip.py` 验证原门禁、执行一次和 checkpoint；`tests/live/test_file_change_capture.py` 使用真实 E2B，只写一次性 sandbox 合成文件并 finally kill，不触碰本机工程或 RFEM/Rhino。默认跳过；显式设置 `RUN_FILE_CHANGE_CAPTURE_LIVE=1` 并按既有 live 环境加载 E2B 凭据后运行 `uv run python -m pytest -q tests/live/test_file_change_capture.py`。不把凭据写进日志。浏览器与 E2B gate 不能代替 [Windows 原生验收](../../apps/desktop/tests/e2e/tool-activity-tauri-checklist.md)。

最后核实：2026-10-30

OpenDesign 的测试按 runtime owner 分层。当前代码、配置和本次实际命令输出高于历史快照或计划。

## Desktop Frontend

### Responses 与 MCP 工具图片

2026-10-30 推理回归的 focused 检查包含 `tests/agent/test_reasoning_stream.py`：OpenAI Luna/Terra 与 DeepSeek 的 Responses SSE 夹具经过生产模型、LangChain chunk 合并、checkpoint 序列化与已安装 assistant-ui 官方 converter，验证推理增量和完成态；同组测试另覆盖并行工具参数、提前断流与取消关闭。真实 Provider 的推理流/checkpoint gate 在 `tests/live/test_mcp_media_responses.py`，与真实 MCP 图片 gate 使用同一个显式开关。

浏览器标准用例在 `tests/e2e/tool-activity.spec.ts`；真实 Provider 页面用例在 `tests/e2e/responses-reasoning-live.spec.ts`，默认 skip。`playwright.responses.config.ts` 使用 Next 官方 `--webpack` 开发服务、原 LangGraph HTTP fixture 和原产品 Runtime；启动等待允许 180 秒，避免把字体 CDN 下载耗时误记成推理路径失败。浏览器 permission fixture 仅在 development 生效，因此静态 production 构建不能替代这个门禁。该验收使用真实 Provider 与合成数学问题，不调用工程软件，也不能代替 Tauri WebView 验收。从 Desktop cwd 显式运行：

```powershell
$env:RUN_RESPONSES_REASONING_E2E = "1"
$env:E2E_FRONTEND_PORT = "3018"
uv run --project ../backend --env-file ../backend/.env.agent pwsh -NoProfile -Command 'pnpm exec playwright test --config playwright.responses.config.ts'
```

Agent Server 从 `apps/backend` 运行 Responses/媒体契约和 MCP/checkpoint 集成：

```powershell
uv run python -m pytest -q tests/agent/test_models.py tests/agent/test_responses_transport_contract.py tests/agent/test_media_limits.py tests/agent/test_media_results.py tests/agent/test_tool_media_middleware.py tests/agent/test_media_checkpoint.py tests/integration/agent/test_mcp_media_roundtrip.py
```

Desktop 从 `apps/desktop` 运行共享 ToolFallback、TaskCard、Run Activity 与任务呈现 Jest；检查 Agent 生成的 artifact schema/type 是否漂移，并运行工具活动浏览器测试：

```powershell
pnpm run check:media-result-contracts
pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/__tests__/tool-fallback.aui.test.tsx src/components/assistant-ui/elements/__tests__/task-card.aui.test.tsx src/features/chat/components/__tests__/run-activity-presentation.test.tsx src/features/chat/components/__tests__/task-presentation.test.tsx
pnpm exec playwright test tests/e2e/tool-activity.spec.ts
```

真实 Provider 检查默认跳过。仅在明确执行 live gate 时，在 Agent Server 当前 shell 中设置 `RUN_MCP_MEDIA_RESPONSES_LIVE=1` 并运行 `uv run python -m pytest -q tests/live/test_mcp_media_responses.py`；该矩阵包括 GPT-6 Luna、GPT-6.1 Terra 与 DeepSeek Flash 的合成工具图片，以及 DeepSeek V4 Pro 的文本工具路径，并可能产生费用。失败、无凭据与 skip 分开报告。真实 Windows Tauri WebView/Rhino 操作按 [MCP 媒体清单](../../apps/desktop/tests/e2e/mcp-media-tauri-checklist.md)独立记录；浏览器 fixture、离线 Responses 构造和 live 模型结果不能互相替代。

2026-10-30 实测：Agent 最终 focused 回归 `64 passed, 1 warning`；全量 pytest 曾运行至结束，为 `1252 passed, 60 skipped, 9 failed, 2 warnings`，失败仍在既有 canary、Composer registry、E2B/general-purpose 子 Agent 断言、skills 虚拟路径和 runtime control API；focused 在后续 GPT 参数与测试 loop 调整后重跑。Desktop typecheck、媒体生成契约、build 通过；全量 Jest 为 `709 passed / 1 failed`（既有 Conversation layout），lint 为 `0 errors / 4 warnings`，全量 Prettier 有 12 个既有文件失败。最终 `playwright.responses.config.ts` 包含真实 DeepSeek Flash/GPT Provider 到产品页面的增量推理、完成态、刷新回放，以及原工具/取消/图片回归，共 `10 passed`；该轮使用 Next 官方 webpack 开发服务，字体 CDN 曾重试。Turbopack 字体启动失败、被并行构建干扰的开发服务和 production 静态产物权限 fixture 不适用的尝试均不计为通过。真实 Provider 的图片、文字工具及推理六项分批通过：最近一次全文件运行曾为 `5 passed / 1 failed`，Pro 首次工具参数错误导致原先“首个工具必须成功”的断言失败；用例改为检查整个往返中成功的工具结果，允许 Agent 从错误恢复，定向重跑该项 `1 passed`。Provider 用例共用 module event loop，避免官方缓存 HTTP client 被上一用例的已关闭事件循环复用。正常 product build 已重建；Tauri WebView 未执行本轮验收。

2026-10-29 实测：Agent Responses/媒体及 MCP focused pytest 在依赖断言更新后 `60 passed, 1 warning`，`uv lock --check` 通过，默认 live 文件 `3 skipped`。全量 Agent pytest 曾得 `1245 passed, 57 skipped, 11 failed`；其中两个旧依赖精确版本断言已更新并由 focused 重跑验证，剩余失败位于本次范围外。Desktop `pnpm run typecheck`、`pnpm run check:media-result-contracts`、focused Jest（4 suites / 43 tests）、`pnpm run lint`（0 errors / 4 warnings）及 `pnpm run build` 通过；全量 Jest 有 1 项既有 Conversation layout failure。标准 Playwright 全量为 `64 passed, 1 skipped, 7 failed`；媒体图片和错误后继续两个场景在标准及 browser-mode 各 `2 passed`。全量 format check 有 12 个既有/无关文件未通过；媒体任务所属源码与生成契约通过 targeted Prettier。未运行真实 Provider/Tauri/Rhino gate。

### 线程加载与原生 Agent HTTP

就近 Jest 覆盖协调器的快速/慢读、十秒期限、身份切换、失败重试与保留草稿的原位刷新；`chat.spec.ts`、`approval-presentation.spec.ts` 和浏览器模式验证真实官方 Runtime 展示。运行 `pnpm run check:agent-http-contracts` 检查 Rust 生成 DTO/Schema。Windows 从 `apps/desktop` 运行 `pnpm run test:native:agent-http`，使用独立隐藏 Tauri WebView、自有 loopback fixture 和当前生产 IPC/fetch；并发流、SDK 读取、二进制完整性与取消结果保存在自有临时目录。`--ui --dataset dense` 挂载生产 providers 与完整 `MyAssistant`，分别统计历史、state、END、项目就绪读取，并检查后台运行、审批和工具／来源呈现；数据和 Agent HTTP 仍是 synthetic fixture，功能通过与性能门槛通过分别报告。真实产品另以同一批已访问线程分别执行小线程、中等线程各至少二十次切回，记录分段 P50/P95、长任务、全部读取后绘制与可交互状态；CPU Profiler 采样与不采样的时延验收分开。详细依赖、隔离方式与证明边界见[原生 fixture](../../apps/desktop/tests/native/README.md)。该命令不启动模型或 Provider，也不能代替真实 Agent/完整产品数据集的性能验收。

### 前端视觉与交互验收

本节是 2026-10-07 更新的验收方法，不是本轮产品测试结果。适用于后续前端变更；视觉/状态标准见 [Design System](../../apps/desktop/docs/design-system.md#布局与可访问性验收)，工程与性能标准见[Frontend 工程规范](../../apps/desktop/docs/frontend-engineering.md#性能改进顺序)。

先用一句话确定目标流程：入口页面 → 操作/状态 → 预期渲染与权威结果。例如 `/` → 会话重命名失败 → Dialog 保留输入、显示安全错误并可重试。先执行 owning component/hook/client 的 focused Jest 与相关既有 E2E，再执行 Desktop 作用域要求的全量命令；本节不新增 script、依赖或 fixture 能力。

| 证据                                      | 检查内容                                                                | 能证明什么                                         |
| ----------------------------------------- | ----------------------------------------------------------------------- | -------------------------------------------------- |
| source/contract 与 focused tests          | owner、异步 identity、错误、安全 gate、状态映射                         | 具体边界和行为；不证明视觉几何                     |
| 全量 typecheck/Jest/lint/format/build/E2E | 既有作用域命令与实际退出码                                              | 类型、构建与自动化回归；历史结果不能替代本次执行   |
| 真实浏览器探索                            | 页面 URL/title、有效内容、无框架 error overlay、console、目标交互后状态 | 页面确实渲染且动作生效                             |
| 同状态截图比对                            | 固定尺寸、主题、数据、设计基准与实际渲染                                | 文案、布局、字体、颜色、间距/容器、图标与响应式    |
| Windows Tauri WebView                     | picker/clipboard/IME、焦点、缩放、Host lifecycle 和适用的原生流程       | 对应 native 边界；不外推未执行的工程软件/installer |

探索渲染界面时，按当前会话 Browser skill 的可用性和工作流优先使用 Browser；不可用时按 skill 记录原因并使用仓库 Playwright，调用失败后的 fallback 遵循该 skill 的许可规则。Browser 探索不能替代版本控制中的 `pnpm run test:e2e`。已有 Playwright 固定串行和 fixture 隔离配置，不能为加速共享有全局 marker 的 fixture 或复用日常 Agent state。

视口按 Design System 覆盖标准/窄/宽桌面和一个浏览器响应式尺寸；同时检查浅色/深色、空/密集/长文本、错误、加载与目标流程的重要状态。浏览器测试不代表移动产品支持。涉及 native 输入或 Host 行为时，另运行适用的现有 Tauri checklist，不以 Chrome 结果替代。

主要 redesign 保留已明确的设计基准和最新渲染截图，直接查看二者，至少比较文案、布局、字体、配色、间距/容器五项，并记录图标与重要状态差异。截图尽量同尺寸；无法做到时明确限制。无设计稿的小修以既有页面和 Design System 为基准。临时截图、trace、QA 脚本默认置于仓库外；不新增永久 QA 报告或以设计示例冒充真实结果。

报告最少包含：改了什么、测试环境/数据、实际命令与结果、目标交互观察、截图/差异修复、未执行的 native/external checks。性能另记录 production build、设备/数据规模与前后测量；不能用 dev build 数字声明生产优化。失败和 skip 分开说明，不把一次点击、build 成功或 mock 成功写成完整产品验收。

### 项目目录编辑与 Workspace 身份

Frontend 的 Workspace catalog、selection、projection、client 与编辑组件使用就近 Jest；`tests/e2e/workspace-editing.spec.ts` 与 `workspace-preflight.spec.ts` 验证真实浏览器中的菜单悬停/键盘、失败重试、移除后的未分组、刷新和已有会话继续发送。API focused 为 `tests/integration/workspaces/test_workspaces_api.py`、`test_workspace_migrations.py`、`test_workspace_runtime_binding.py`、`test_workspace_snapshot_service.py` 与 `knowledge/test_knowledge_migrations.py`，使用独立临时 PostgreSQL；覆盖旧库升级、重复升级、同目录 ID、名称边界、保留文件、binding 与 Tauri-only 路径权限。

2026-09-27 实测：Frontend 全量 Jest 97 套件 / 444 项、生产构建、typecheck、附件/审批生成检查及 Workspace focused lint/format 通过；浏览器专项 3 项通过。Rust 全量 test、fmt 与 Clippy 通过。Agent focused 577 项通过，full 首轮 628 passed / 16 failed / 16 errors / 49 skipped，修正第三方 LangSmith 名称后相关检查通过，复跑 8 个生命周期集成项仍在 Windows `Get-CimInstance` 五秒超时处失败。API full 首轮 532 passed / 16 failed / 16 skipped；命名相关历史 schema 与目录变量问题已修正，最后上述 PostgreSQL focused 10 项全部通过。完整 suite 仍有原有同步 fixture（relativePath、stage enum、租约假设）、共享测试库连接耗尽及 knowledge route 依赖 55432 的失败；mypy 仍报告 `service.py` 的可空 sandbox generation 类型问题。全量 Frontend lint 另有消息/时间线的 14 个错误，format 仍有其他文件未通过，不宣称全仓通过。

真实 Tauri 验收与浏览器 fixture 分开：原生验证了重命名不改路径、删除保留 active/binding version、历史会话移至未分组并继续真实模型回复、恢复原目录 ID、重启可读取及浅深主题完整路径卡片。本机迁移核对 22 张表原字段/ID/关系与 2 条历史 Thread；本机附件表和当前授权 grant 为空，附件/授权范围兼容由跨层契约和确定性测试覆盖，不把空表称为真实附件或历史授权恢复验收。安装包和任意硬杀恢复未验证。

2026-10-13 开发阶段单版本决定：旧 Agent 消息/引用、旧 Thread 只读 UI、跨版本 checkpoint 兼容与切换验收明确不适用。当前 schema、非法输入、真实权限拒绝和审批测试继续保留；原生子会话 ReadonlyThreadProvider 继续使用。清理只跑受影响静态/类型、单元及现有合成浏览器，不运行真实 Tauri/Provider/知识服务、长期 checkpoint 或切换，不改真实用户记录。当前结果见[联合验收清单](../../apps/desktop/tests/e2e/official-assistant-ui-tauri-checklist.md)。

### 聊天附件专项

API unit 执行 `uv run --frozen pytest tests/unit/modules/attachments -q` 和 `tests/integration/test_attachment_*.py`。集成测试沿用临时 PostgreSQL fixture；受限转换测试要求先构建 `attachments-markitdown:0.1.8`。`test_attachment_cross_service_http.py` 通过真实 loopback HTTP 和 Agent 独立 uv 环境检查跨服务 generated client、hash 和官方 read_file。

Agent unit 执行 `uv run python -m pytest tests/agent/test_attachment_*.py -q`，以及 `scripts/generate_attachment_contracts.py --check`、`scripts/export_attachment_control_openapi.py --check`。API 的生成检查为 `scripts/export_attachments_openapi.py --check`。这些脚本不启动业务服务。

Desktop 执行 `pnpm run check:attachment-contracts`、附件 adapter/runtime 的就近 Jest，以及 `pnpm exec playwright test tests/e2e/attachments.spec.ts`。Playwright 的附件 HTTP 使用边界 double，验证真实官方 runtime/UI 与 LangGraph history；它不证明 API 原件持久性，该部分由真实数据库和跨服务 HTTP tests 验证。

已配置 Agent 私有凭据后，显式设置 `RUN_CHAT_ATTACHMENTS_LIVE=1`、`LANGSMITH_TRACING=false`，运行 `uv run --env-file .env python -m pytest tests/live/test_chat_attachments.py -q`：对 GPT-6 Luna 和 GPT-6.1 Terra 分别发送合成 PNG/PDF，创建并回收测试自有 E2B，产生模型/E2B 费用。Windows Tauri picker、paste、drop 与安装包是单独的 native gate，不能由 Chrome 替代；已执行 TXT/DOCX/下载/正常关闭恢复及尚未通过的条目见[原生清单](../../apps/desktop/tests/e2e/chat-attachments-tauri-checklist.md)。

在 `apps/desktop` 执行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
```

插件与技能目录的定向门禁使用 `pnpm test -- --runInBand src/features/plugins/components`、`pnpm run check:plugin-contracts` 和 Agent Server 的 `uv run --frozen python -m pytest -q tests/integration/agent/test_local_plugin_runtime.py`。原生验收在 Windows 从桌面目录运行 `pnpm tauri dev --no-watch`，用 Tauri MCP 打开插件页、安装官方签名包并从聊天调用工具。通过 `/mcp` 读取当前聊天状态。暖态开关测量在真实 WebView 上从提交设置请求计时到解析 Agent Server 保存回执，安装、冷启动及聊天调用分别取证。原生 RFEM Service 与 WebView 重连后的工具审批结果见 [RFEM 验收清单](../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md)。

MCP 工具发现、目录刷新和审批的回归从 `apps/backend` 执行。

```powershell
uv run --frozen python -m pytest -q tests/integration/agent/test_plugin_runtime_discovery.py tests/integration/agent/test_mcp_catalog_cache.py tests/agent/test_dynamic_plugin_approval.py
```

回归使用真实 stdio 测试连接器和确定性模型，覆盖同轮冷启动发现、审批恢复、目录变更、断线、参数完整性及过期调用拒绝。原生验收使用实际模型和签名插件，在测试文档从普通消息发起操作，经现有审批后读取工程软件状态，验证实际后条件。

- Jest/Testing Library 测试就近放在 `src/**/__tests__/`，覆盖 Root Layout、Typography CSS contract、`(chat)` nested/parallel layouts、conversation/sidepanel pages、global/chat leaves、`MyAssistant`、next-themes、lifecycle client/hook 和官方组件组合。
- `next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`；`out/` 不得保留 Google Fonts 运行时 URL。
- `tests/e2e/chat.spec.ts` 启动 Next dev port `3000` 和 `start_chat_e2e.ps1` 管理的 deterministic LangGraph server port `8123`，验证 landmarks、named slots、键盘分隔条、对话/产物默认比例、官方 Composer 的中文可访问名称、空 draft 发送禁用、Enter/Shift+Enter、`20rem` 理想最小宽度与 `48rem` 最大宽度的居中响应式几何、ModelSelector 位于 Send/Stop 左侧、静态 model/reasoning 选择写入下一次 command configurable context、Send/Stop 切换、取消后再次发送、单次 run 和 Light/Dark/System 浏览器行为；没有 Runtime capability 时附件与听写控件不可见。
- `tests/e2e/todo-list.spec.ts` 通过真实 LangGraph fixture 验证 Todo 状态流、内嵌卡片的开合与键盘焦点、会话隔离、刷新恢复、取消/失败后的未完成计划，以及卡片和箭头居中、窄窗口和六行滚动上限。Todo Jest 覆盖状态映射、校验、摘要、开合和 loading/error 行为。卡片尺寸由真实浏览器验证。
- `tests/e2e/typography.spec.ts` 验证 Noto Sans SC/Geist Mono computed stack、本地 `_next/static/media` 字体请求、Light/Dark、中英文混排以及宽窄 viewport。
- `tests/e2e/browser-development.spec.ts` 使用独立 `playwright.browser.config.ts`，以 `NEXT_PUBLIC_BROWSER_DEV=1` 和 fixture loopback URL 启动 Next，验证 browser client 的真实 `/ok`/assistant 探测、Thread List 历史加载、Composer 发送与流式回复。它不使用 Tauri IPC，也不替代真实 `pnpm run tauri dev` smoke。

官方 Run Activity／原生任务 focused gates：

2026-10-13 修复验证：已用同一消费者交付记录证明快速任务的自动附加订阅可在首次读取前暂停，或完整values被旧replay覆盖；开发态10秒写盘不是发布门槛。官方ChatOpenAI/标准SubAgent、无应用接线与观测的对照仍可复现，改用官方scoped详情20次通过。生产等价完整11例各5次，串行两轮均55 passed，后一轮覆盖最终代码；真实child tool ID/结果关联与错误状态均有断言。详情仅展开时挂载同一stream的官方useMessages/useValues，转换/只读渲染全部调用公开库接口，没有应用消息链路。Agent owner654、full737 passed/49 skipped；Desktop full93套件/450项、typecheck/build通过、标准E2E 46 passed、browser E2E 24 passed；未完成门槛见联合验收清单。Jest对官方LangChain ESM使用既有Next/SWC transform，不用模块全mock冒充生产证明。

任务详情断言真实tool identity、args、对应返回、status与公开reasoning，不以工具计数按钮、父回答或task complete代替记录就绪。Card/工具的data-tool-call-id只暴露原ID；成功结果中的search_tool_call_id需对应该记录，刷新前后parent task ID保持。普通错误从canonical ToolMessage.status读取，不从业务文字猜。调试可临时观察公开ThreadStream.subscribe/iterator的同一消费者，不能比较不同订阅数量就声称顺序；全部观测移除后各关键例至少5次。专用knowledge Playwright配置必须同时设置E2E模式的Agent/API URL和token，Next按独立distDir运行；不要和同一workspace的next build并行，类型生成仍可能清理dev缓存。合成HTTP响应的hold/release每次消费后复位，重复历史用例用唯一合成标题和真实task ID校验，不增加生产队列或查询。

2026-10-12 实施验收：Frontend 全量 Jest 93 套件 / 449 项、类型、生成检查与构建通过；实际 Server 私有图像/候选发布门禁已执行，原生 CompiledSubAgent 后端全量 733 passed / 49 skipped，并发 Server 10 项通过。公开 SDK 低层复现仍保留“消息数应为 2”的 assertion，但它不是产品根因证明；先核查原生 SubAgent/CompiledSubAgent、真实 discovery/selectors、官方 part.messages、原版与应用 TaskGroup 以及 DOM。浏览器按真实工具名称检查 args/result/error 与刷新记录，不硬编码 1 tool call；运行中验收由测试驱动控制合成 HTTP 业务响应，不能放慢 SSE 掩盖消息回退。当前 graph schema 为 agent-sources-20261012，服务器严格准入保留；前端版本常量及旧版只读 UI 于 2026-10-13 退役。实际浏览器、原生、真实模型结果见[联合验收清单](../../apps/desktop/tests/e2e/official-assistant-ui-tauri-checklist.md)，失败门禁不能被 focused Jest 替代。

```powershell
cd apps\backend
uv run python -m pytest -q tests/agent/test_chain_of_thought_fixture.py
cd ..\..\desktop
pnpm exec jest --runInBand --runTestsByPath src/features/chat/components/__tests__/run-activity-presentation.test.tsx src/features/chat/components/__tests__/task-presentation.test.tsx src/features/chat/components/__tests__/source-presentation.test.tsx src/features/chat/components/__tests__/approval-presentation.test.tsx
pnpm exec playwright test tests/e2e/tool-activity.spec.ts
pnpm exec playwright test --config playwright.browser.config.ts tests/e2e/tool-activity.spec.ts
```

标准与 browser-mode 配置均支持 `$env:E2E_FRONTEND_PORT="3137"`，并使用独立 Next 构建目录，避免占用正在运行的 Tauri dev port `3000`。两套夹具仍共用测试端口 `8123/8124`，必须顺序运行。Agent full pytest 如与原生服务的默认状态目录锁冲突，设置独立的绝对 `AGENT_SERVER_STATE_DIR` 后重跑，不停止用户服务。

fixture Playwright 只证明 part partition、刷新 hydration、单一 approval action owner 与取消展示；真实 Tauri WebView 另验 native composition，Agent checkpoint 另验 server boundary，外部 Provider 另验真实 tool contract/side effect。任一门禁都不能替代 production-like persistence 或 hard-kill durability。字体网络失败也不得被 tool focused suite 掩盖为全量通过。

2026-09-15 的真实 Tauri 工具活动局部验收使用新建的空 managed Workspace、一个内部 `write_todos` 轮次和一个需 Ask 审批的离线 E2B `execute` 轮次。WebView 折叠/展开、独立审批卡及 `允许一次` 是 UI/提交证据；另从 Agent checkpoint 核对两次 tool call、两次 tool result 与两个 completed UI boundary。历史轮在下一轮后保持 Timeline 的回归由 focused Jest 先 RED 后 GREEN，并在实机重新选择 Thread 后复验。首次审批提交曾得到 422，重开 Thread 后单次重试才成功；这不是“审批始终一次成功”的证据。拒绝路径、完整 loading/live-region 时序、强制杀进程后的最新 checkpoint durability、Provider 和生产发布仍需分别验证。

`apps/desktop/public/` 是可选的用户静态资源目录，不属于当前 Phase 2 E2E 门禁。deterministic fixture 只证明 wiring、stream、cancel、主题和 run cardinality，不证明真实 model、credential、Tauri WebView、Provider、RFEM 或 production installer。

### Phase 2/3 Workspace、Thread 与 execution 路径

`tests/e2e/workspace-preflight.spec.ts` 和对应 Jest tests 覆盖 managed/linked Workspace create、native folder intent 的安全摘要、cancel/duplicate-root/relink、empty-Thread preflight、New 清空 draft selection、当前 Thread 的不可用/冲突 Send reason，以及按 Workspace 分组的同一 Thread store。普通对话不等待 E2B readiness；readiness 请求按当前 Thread 区分。`thread-list-adapter` tests 还验证稳定 UUID、不可变 `workspace_id`/`workspace_binding_version` metadata、stable retry 的远端重读和 mismatch rejection。

`tests/e2e/workspace-execution.spec.ts` 在 browser-mode 中启动 test-owned api-server/Agent stack，以唯一临时 PostgreSQL database/data dir 和 E2B factory-boundary fake 覆盖真实 HTTP snapshot/Thread task/overlay/ChangeSet/recovery wiring；fake 不能绕过 production path/hash/lease/journal validation。生产 bundle 扫描必须确认不存在 fixture readiness marker 或 runtime/credential 名称。原生 picker raw path、API private storage、lease/sandbox ID 与 runtime credential 不进入 WebView、Thread metadata 或普通日志。

## Agent Server

统一插件的确定性 discovery 测试使用独立插件源码仓库的内部 fixture。默认源码位于同级 `opendesign-plugins/tests/fixtures/fixture-engineering`；先在其中的 `connector/` 运行 `uv sync --frozen --extra test --extra build`，再执行下列 Agent 命令。fixture 自己维护环境与锁；Agent 测试只通过受控 subprocess 和标准 MCP 观察自包含 staged 制品，不 import Provider 包。`MANAGED_PLUGIN_FIXTURE_SOURCE` 可指定测试源码根，`MANAGED_PLUGIN_FIXTURE_STAGED` 可指定已构建的测试制品。缺少源码或独立环境属于测试准备失败，不能作为行为红灯。

该 fixture 使用真实 MCP 声明和 Windows embedded CPython；首次构建需要下载并校验锁定的 runtime／Windows wheels。metadata 模式拒绝全部调用，execution 只操作隔离的合成文件。它不连接 RFEM／Rhino、不产生模型或 E2B 调用，也不替代真实工程后条件验收；已安装主程序不依赖这个测试源码路径。

```powershell
cd apps\backend
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

`tests/agent/test_todos.py` 通过真实 Deep Agents 默认 Todo middleware、应用 runtime tool selector 和确定性 model 验证 `write_todos` 的状态流、整表替换、checkpoint 与官方输入/输出 schema。`tests/integration/agent/test_agent_server_persistence.py` 启动标准 LangGraph CLI，创建 thread、执行消息、停止并重启 server，再检查 server-owned messages 和 todos。它证明 Agent Server persistence contract；Frontend 的会话切换与刷新由对应 Playwright 用例单独验证。

`tests/test_langgraph_config.py` 还锁定主 Agent Server 的 browser-development CORS：唯一允许来源是 `http://localhost:3000`，credentials 关闭，且不允许 `https://example.com` 或 `Origin: null`。

Phase 3 deterministic integration 位于 `tests/integration/agent/test_workspace_bound_run.py`、`test_workspace_runtime_recovery.py` 及相邻 contract tests。它通过 test-owned HTTP stack 验证 immutable snapshot、Thread task/overlay、不同 Thread 在同一 Workspace 下独立执行、no-op 与 add/modify/delete、冲突 export/abandon、cancel/partial transfer、Agent crash、API journal recovery、relink invalidation、credential/provider unavailable、zero secret/path exposure 和后台 exact-generation cleanup。迁移/并发/崩溃 gate 的 PostgreSQL 实测仍需独立运行，fake service 不替代数据库证据。

### Thread-scoped sandbox lifecycle（2026-09-24）

Agent focused control/recovery suite 验证所选 Thread 的 readiness、纯聊天零 E2B 要求、approval draft identity 和自动清理分类。`tests/agent/test_lazy_workspace_backend.py` 验证 Deep Agents 官方 backend contract 的惰性调用和并发合并；`tests/agent/test_task_sandbox_reconciler.py` 验证安全状态与后台回收策略。Desktop readiness/send gate tests 验证新 Thread 不受另一 Thread 的 E2B 状态影响，且界面不提供日常 sandbox cleanup/recovery controls。

前轮实际结果：Agent lifecycle control/recovery focused 命令为 `11 passed, 15 skipped`；Agent full pytest 为 `632 passed, 44 skipped, 1 warning`；API full pytest 为 `435 passed, 87 skipped, 1 warning`；Desktop full Jest 为 `88 suites / 404 tests passed`，typecheck 与 static build 通过。Workspace execution/preflight 的 3 个 Playwright case 通过；Desktop 全量 Playwright 为 `21/31`，10 个失败位于 approval、assistant-ui、permission profile、plugin progress 与 tool timeline 流程。当前工作树的全量 lint 在 assistant-ui/session-timeline 路径报告 14 个错误，全量 format check 有 11 个文件未通过；Thread lifecycle 变更文件的定向 lint/format 检查通过。该轮未运行 live E2B、真实 PostgreSQL migration/concurrency/hard-kill、Tauri WebView；这些状态不能由确定性结果替代。当前真实 E2B 局部验收见下文。

2026-09-24 后续修复验收：当前 Thread-scoped 生命周期的 2 条真实 E2B 测试通过，现有离线/联网网络姿态测试 1 条通过，三条均核查专属 marker 无残留。Agent full `uv run python -m pytest -q` 使用独立状态目录为 `644 passed, 46 skipped, 1 warning`。focused suite 首轮 `565 passed, 1 failed`，唯一失败是 Windows 0.2 秒子进程启动竞态，单独复跑 `1 passed`；全量复跑同项通过。真实 PostgreSQL、完整 profile transition 和 native Tauri 仍待验收。

### Phase 6 approval resume（已完成：受控生命周期边界）

从 `apps/backend` 运行
`pwsh -NoProfile -File tests/support/run_phase6_database_tests.ps1`，runner 创建随机命名、
带专用 owner label 的一次性 PostgreSQL 容器；HTTP 测试另建独立数据库、临时 API data
与 provider 代用品状态。不得指定日常数据库。默认 pytest 未提供隔离数据库时跳过这些
跨服务测试，不可把 skip 计为通过。

本轮隔离 runner 的完整 Phase 6 HTTP/Agent 矩阵为 **26 passed, 1 warning**
（11m57s），覆盖 deny/once/thread、exact subsequent grant、ordered mixed batch、
Agent restart、20 次 duplicate-response race 与 Workspace execution regression。
2026-09-13 follow-up 将 lock 内 `langgraph-api` 升至 `0.14.0`，并让 Windows process
test harness 直接启动当前环境的 `langgraph` executable，而不是把 `uv` wrapper 当作
服务进程；正常 stop 日志必须经过 lifespan shutdown 与 persistence flush。focused
persistence/restart group 为 **4 passed**，最终 Agent Server 全量 pytest 为
**488 passed, 40 skipped, 1 warning**（6m40s）。Phase 6 于 2026-09-14 按受控生命周期
边界完成；该测试证明受控 stop/restart，不证明
任意硬杀前十秒 background file flush 已完成。

`tests/live/test_e2b_approval_resume.py` 同时要求 `RUN_E2B_LIVE_TESTS=1`、
`RUN_E2B_APPROVAL_LIVE_TESTS=1` 和 `E2B_API_KEY`，以
`uv run --env-file .env --frozen python -m pytest -q -m live_e2b_approval tests/live/test_e2b_approval_resume.py`
执行。默认零 hosted resource；开启后会计费，并按本次精确 correlation 清理。
它验证生产 middleware/session/gate 与真实离线 E2B，但 API 是测试 port、本地 harness
是重新编译，不能替代独立 HTTP 进程重启或真实 Tauri 证据。

Desktop 的 `tests/e2e/approval-presentation.spec.ts` 同时进入标准与 browser-mode
Playwright suite；`pnpm run test:compatibility:approval` 继续验证官方 hooks/wire protocol。
最近一次完整 Desktop run 为 Jest **71 suites / 276 tests**、标准 Playwright
**27 passed**、browser-mode **15 passed**；compatibility suite **6 passed**，production
build、typecheck 与 lint 通过。
真实 Tauri 验收已在隔离 debug seam 中执行。启动器正常模式仍固定使用仓库 Agent CWD，
可能触及日常 `.langgraph_api`；因此本轮没有用该模式直接验收。仅在
`TAURI_TEST_MODE=1`（debug build）且同时提供绝对路径
`AGENT_SERVER_TEST_STATE_DIR=%TEMP%\\opendesign-phase6-agent-<run-id>` 和该目录内的
`AGENT_SERVER_TEST_CONFIG` 时，Rust launcher 才接受测试路径，并使用仓库 Agent `.venv` 的 Python
直接运行 LangGraph CLI，以临时目录作为子进程 CWD。路径必须是 `%TEMP%` 的直接子目录，
配置必须位于该目录；release build 和缺失/越界路径都会拒绝。该 seam 不读取、复制、
清空或覆盖仓库 `.langgraph_api`。

本次真实 WebView 观察：Ask deny/once/thread、受控关闭/重启后的 pending card/transcript
hydration、同 generation reconnect、服务端 Thread grant、第二个精确相同 action 自动允许，
以及同 tick 重复激活只产生一次 resume/side effect 均通过。Agent checkpoint 最终为零
interrupt/pending action，Workspace/lease/generation 计数与精确文件内容一致。清单见
`apps/desktop/tests/e2e/approval-phase6-tauri-checklist.md`。这构成真实 Tauri 业务路径证据，
但仍不能把受控 shutdown、bridge smoke、HTTP matrix 或 browser fixture 当作任意硬杀的
crash-durability guarantee。

### Phase 3 billable offline E2B（显式 opt-in）

`tests/live/test_e2b_workspace_execution.py` 默认跳过；只有 `RUN_E2B_LIVE_TESTS=1` 与调用进程中的 `E2B_API_KEY` 同时存在时才创建真实 hosted resource。它验证 `secure=true`、creation-time internet deny、无 injected env、官方 `AsyncE2BSandbox` upload/download/execute、逐字节 hash、DNS/HTTP deny、secret absence、connect/is_running/kill 和 owner-specific finally cleanup。不要打印 key、账户信息、sandbox ID 或 Workspace 内容。

```powershell
cd apps\backend
$env:RUN_E2B_LIVE_TESTS = "1"
uv run python -m pytest -q -m live_e2b tests/live/test_e2b_workspace_execution.py
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

### Phase 5 online E2B generation（显式 opt-in）

当前 Thread-scoped 生命周期的真实 E2B 验收位于
`tests/live/test_task_sandbox_lifecycle.py`：联网 task 走生产 session/lifecycle 创建、
执行命令、正常结算与 kill-confirm；另以真实离线实例验证无 retention policy 时旧版
`cleanup_required` 的身份核对与回收。测试用测试 API、内存 Store 和测试同步器，
不覆盖真实 PostgreSQL、native Tauri 或 profile transition。每条测试只查询并清理自己的
creation marker，且把测试实例的超时限制为 300 秒。

```powershell
cd apps\backend
$env:RUN_E2B_LIVE_TESTS = "1"
try {
  uv run --env-file .env --frozen python -m pytest -q -m live_e2b tests/live/test_task_sandbox_lifecycle.py
} finally {
  Remove-Item Env:RUN_E2B_LIVE_TESTS
}
```

`tests/live/test_e2b_online_generation.py` 只有在 `RUN_E2B_LIVE_TESTS=1`、
`RUN_E2B_ONLINE_LIVE_TESTS=1` 和调用进程中的 `E2B_API_KEY` 同时存在时才创建真实
hosted resource。它分别验证 offline/online create-time posture、独立 generation、
HTTPS reachability、精确 correlation ownership、online kill-confirm 与下一次运行的
generation rotation；每个用例在 `finally` 中清理，只查询自己的 marker。默认收集不得
创建资源；不要打印 key、账户信息、sandbox ID、raw path 或 Workspace 内容。

```powershell
cd apps\backend
$env:RUN_E2B_LIVE_TESTS = "1"
$env:RUN_E2B_ONLINE_LIVE_TESTS = "1"
uv run --frozen python -m pytest -q -m "live_e2b or live_e2b_online" tests/live/test_e2b_workspace_execution.py tests/live/test_e2b_permission_gate.py tests/live/test_e2b_online_generation.py
Remove-Item Env:RUN_E2B_ONLINE_LIVE_TESTS
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

### E2B hosted compatibility（显式 opt-in）

`tests/live/test_e2b_sandbox.py` 默认跳过，绝不创建远程 sandbox。它只使用调用环境中已有的 `E2B_API_KEY`；不得把 key、sandbox 内环境值或用户 Workspace 内容打印到测试输出。真实 E2B 运行会产生 hosted compute 费用，运行前应在 E2B dashboard 核对当前账户、额度、并发和最长运行时间；完成后确认本轮 `phase0-compatibility` sandbox 均已清理。

```powershell
cd apps\backend
uv run pytest tests\live\test_e2b_sandbox.py -q # 默认 SKIP

$env:RUN_E2B_LIVE_TESTS = "1" # 仅在 E2B_API_KEY 已存在时设置
uv run pytest tests\live\test_e2b_sandbox.py -m live_e2b -q
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

动态 network update 和 beta pause 是独立诊断：分别还需 `RUN_E2B_NETWORK_UPDATE_TESTS=1`、`RUN_E2B_BETA_PAUSE_TESTS=1`。它们的跳过或失败不能替代 create/connect/is_running/kill、文件传输和 creation-time network mode 的稳定证据。

#### Phase 0B 闭环记录（2026-09-09，GO）

Phase 0B 使用当前精确锁定行 `langgraph-cli 0.4.31`、`langgraph-api 0.10.0`、`langgraph-runtime-inmem 0.30.0`。运行时 E2B 证据已覆盖两个并发、`timeout=300`、显式离线创建、文件平面、generation/network 与清理：核心 opt-in 命令为 `3 passed, 2 deselected`（exit 0），动态 network update 为 `1 passed`（exit 0），beta pause 诊断为 `1 passed`（exit 0），并且按 `owner=phase0-compatibility` 元数据复查后没有 running 或 paused sandbox。所有命令都必须在只把 `.env` 加载进测试子进程的前提下运行，不能打印 key、账户标识、余额、sandbox 内容或用户 Workspace 内容。

2026-09-09 UTC 的已认证 E2B dashboard 证据显示账户为 Hobby/Free、hosted compute 可用、最大 session length 为 1 小时、最大并发为 20；不得把截图中的账户标识、额度或付款信息写入仓库。Dashboard 没有单列 pause entitlement，因此又以 `REQUIRE_E2B_BETA_PAUSE=1` 严格运行 beta pause 用例，结果为 `1 passed in 7.36s`（exit 0，未跳过），证明该账户在检查日可执行 pause。结合已通过的显式 offline creation、两个并发、`timeout=300` 和零残留清理，Gate 8 为 `PASS`。这些是有日期的账户兼容性证据，不是永久 plan 承诺；v1 正确性仍采用 kill/recreate，不依赖 beta pause。

`tests/e2e/compatibility/langgraph-protocol.spec.ts` 是只使用公开 JS SDK 的原始 Thread 协议表征：恰好两个 Playwright case，分别覆盖单项 `deny`/`once`/`thread` 和一次批量 parallel response。它在上述后端锁定行通过（`2 passed`，exit 0），因此否定了“升级 `langgraph-api` / `langgraph-runtime-inmem` 才能恢复协议”的原假设，后端 lock 保持不变。

Gate 10 的 RED 基线来自 `@langchain/react 1.0.26` / `@langchain/langgraph-sdk 1.9.25`：原始协议 2 case 通过，但 `langchain-interrupts.spec.ts` 四个 hook case 失败，Server 已保存单项 1 个、parallel 2 个 interrupt，而 UI pending count 为 0。上游 [langgraphjs PR #2722](https://github.com/langchain-ai/langgraphjs/pull/2722) 与 [SDK 1.9.31 release](https://github.com/langchain-ai/langgraphjs/releases/tag/%40langchain%2Flanggraph-sdk%401.9.31) 修复了 submit/hydration 与快速 interrupt replay 的竞态。Desktop 因此精确锁定 `@langchain/react 1.0.32` / `@langchain/langgraph-sdk 1.9.31`，保留 `@assistant-ui/react-langchain 0.0.28` 和单一 production runtime；GREEN 复测 `pnpm run test:compatibility:approval` 为 `6 passed`（exit 0），覆盖三种单项 response 与一次 `respondAll` parallel response。不得用自定义 wire client、第二个 production runtime 或私有 LangGraph API 替代该公开兼容行。

同一最终锁上的 Phase 0B 回归为：Agent Server focused `52 passed`，完整非 live suite `289 passed, 9 skipped`；Desktop typecheck、Jest（26 suites / 102 tests）、focused ESLint、全量 Prettier、static build、browser-development Playwright（1 passed）和 Gate 10（6 passed）通过。广泛 `pnpm run lint` 只复现既有 `MyAssistant.tsx:192` hook 规则错误；标准 `pnpm run test:e2e` 为 `11 passed, 2 failed`，失败仍是既有 model-selector 重复文本和缺少用户提供的 public resource。它们不属于 Phase 0B 改动，也不被误记为通过。

结合 Gate 8 的同日账户/live/cleanup 证据，其余 Gate 1–7、9 的 deterministic 与真实服务回归，以及 Gate 10 的公开协议和 hook-level GREEN，十个 compatibility gate 均为 `PASS`。该 GO 只接受目标 ADR 并允许另写 Phase 1 plan；它不证明 Workspace / WorkspaceBinding、生产 E2B、application-global permission profile 或 Approval Card 已实现。

## Tauri Core

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

从 `apps/desktop` 运行 `pnpm tauri build --no-bundle` 可验证静态导出与 `OpenDesign.exe` 的最终 binary 名称；它不启动真实 Tauri WebView，也不生成 installer。

Rust focused/integration tests 覆盖固定 Agent/API launcher command、typed lifecycle DTO、独立 retry/status、loopback exact readiness、并发 start 的 in-flight 去重、失败后显式 retry、端口冲突、错误分类、API URL-only injection、token/path redaction、picker cancel、minimal IPC surface 与 process-tree cleanup；`cargo check` 同时验证 `Builder::setup` 的 composition 可编译。应用另外公开 14 个插件窄 command，覆盖 list/get/install operation、config/secret、start/stop/reassign/update/uninstall/diagnostics；`build.rs`、autogenerated permission、main capability 和 `generate_handler!` 必须逐项一致。它们不接受通用 URL/path/port/command/environment/tool input，也不授予 filesystem、HTTP 或 shell plugin；debug-only MCP bridge commands 仍是单独的本机诊断面。若完整 suite 受 Windows native binary 影响，必须记录精确 command、exit status 和限制，不能用 focused pass 替代。

Windows EFS acceptance 使用显式 ignored tests，需将 `PLUGIN_STORAGE_TEST_PARENT` 指向现存的 EFS 加密目录后逐项运行：`appends_a_snapshot_in_the_configured_efs_journal_directory`（lib）、`copies_a_package_tree_between_the_efs_staging_and_packages_directories`（lib）、`native_journal_snapshot_persists_in_an_efs_state_directory`（lib）及 `install_publishes_and_recovers_an_artifact_in_an_efs_data_root`（`plugin_installer` integration target）。这些测试只创建唯一探针或由 `TempDir` 管理的隔离树，并清理精确目标；不更改 EFS 设置，也不复用真实安装记录。正常 `cargo test` 会跳过这些 ignored tests。

## Rhino MCP cross-owner verification（2026-09-21）

以下证据区分 Provider、native Bridge、Tauri Host、Agent runtime、Frontend fixture、real Tauri/Rhino 与外部发布。确定性与发布检查通过不表示 Rhino 已启动或真实 Tauri/Rhino 会话已通过。

当前迁移后的消费端 CI 为 `.github/workflows/build-rhino-plugin.yml`：以固定提交检出独立官方插件仓库，与主仓库保持平级；用该仓库的通用发行器生成同一组 ZIP 和 `unsigned-receipt.json`，独立验包后同时传入 `RHINO_RELEASE_ARCHIVE`、`RHINO_RELEASE_TEST_RECEIPT`。`RHINO_BRIDGE_TEST_HOST` 必须指向同次源码构建的协议测试宿主。缺少 receipt 不得给旧格式 ZIP 补造一个回执，也不得跳过集成断言。SDK 由插件仓库的 `global.json` 选择；发行 helper 仅为构建子进程固定 `DOTNET_CLI_UI_LANGUAGE=en-US`，双语言实际构建测试防止本机与 CI 生成不同原生字节，不改变系统语言；两个仓库分别使用自己的冻结环境。此工作流只有读取权限，不含签名、Release 或 Stable 发布步骤；协议测试宿主不证明真实 Rhino 内加载和工程后条件。下表为迁移前的历史验证记录，当前状态应以最新源码及实测清单为准。

| Owner / gate         | 实际验证                                                                                          | 结果与边界                                                                                                                                                                                                                                                                                                               |
| -------------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Provider             | 独立插件仓库 `plugins/rhino/provider` 的 lock、full pytest、Ruff format/check、mypy                        | `386 passed, 14 warnings`；不证明真实 Rhino 调用                                                                                                                                                                                                                                                                         |
| Native Bridge        | `RhinoMcpBridge.sln` restore/build/test，双目标 `net48;net8.0`                                    | build 零 warning/error；45 native deterministic tests passed；不证明在 Rhino 内载入                                                                                                                                                                                                                                      |
| Release package      | 两次 build + independent verifier + anonymous public refetch                                      | 两次 archive SHA-256 一致：`6a363ffa98aeaa55645a3e1e27a07aeee09c054ae88bd75370b0b8c6ae8de494`；verifier 接受 1,960 文件、双 TFM 的 manifest capability digest 与 70/4/2 inventory；v0.1.0 由 `rhino-publisher-v1` 签名并匿名复验，catalog SHA-256 为 `b31d215b029da2cb30b148efdda587abfb88e63742db9352e3dbbb0edc415915`  |
| Agent Server         | 完整 `uv run --frozen pytest -q` 与独立 Rhino release process integration                         | final full rerun `579 passed, 43 skipped, 1 warning`；前一轮有一个 Phase 0 profile-persistence failure，单测与随后全量复跑通过；process test 使用实际 Provider archive、BridgeTestHost 和 Agent MCPAdapter，不启动 Rhino                                                                                                 |
| Tauri Core           | `cargo fmt --check`、Clippy、`cargo test`、`cargo check`                                          | 全部通过；包含 package registry、Yak/lifecycle、Bridge authentication、Agent attachment 与 fail-closed command tests                                                                                                                                                                                                     |
| Frontend             | contract drift、typecheck、Jest、lint、targeted Prettier、build、full Playwright                  | contract/typecheck/Jest `86 suites / 397 tests`/build通过；lint 0 errors、2 warnings；Rhino plugin fixture E2E 通过。完整 Playwright `22 passed / 8 failed`，失败在 approval/chat/permission-profile/tool-activity；没有独立证明其为既有基线。全项目 format check 报 9 个非 Rhino plugin 文件，本轮未改写其它 owner 文件 |
| Real Tauri + Rhino   | [`rhino-plugin-tauri-checklist.md`](../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md) | Case 1 仅部分只读身份盘点，Case 2–14 `OPEN / NOT RUN`；production-signed release 已就绪，但本轮未启动或控制 Rhino                                                                                                                                                                                                        |
| External publication | production signing, GitHub Release, anonymous refetch and Rust verification                       | 全部通过；公开 v0.1.0 asset 已匿名获取并匹配签名 archive/catalog 摘要；应用内 catalog 已加入签名条目且 RFEM 原条目字节未变                                                                                                                                                                                               |

McNeel 当前文档推荐 Rhino 8 Windows multi-target `net48;net8.0`；Rhino 9 转向 `net10.0` 是另一个 target，不在当前 Rhino 8 integration 声明的支持范围内。官方 Yak 安装/卸载在 Rhino 下次启动时生效，因此 Tauri 不代为启动或关闭 Rhino。

2026-11-24 的 RFEM 0.2.0 经签名、本机 stdio 和 Tauri 会话目录验证。RFEM 关闭时仍可为 6.16.0005.287 准备 SDK 2.16.5。随后在真实 RFEM 上验证了八项工具和一次性模型的写入、计算、结果读回及无保存关闭。实际市场安装复现了 Windows 长路径解包错误，0.2.1 修复后 Connector 220 项通过、1 项跳过。Agent Server 1277 项通过、67 项跳过，插件仓库根测试 120 项通过，Desktop 插件页面 Jest 98 项通过。0.2.1 通过正式签名安装，普通聊天验证八项工具及审批，并验证退出手动版本替换后保留当前安装。其余故障场景与验收证据见 [RFEM 验收清单](../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md)。

2026-09-14 插件管理 fresh evidence：Dlubal RFEM Provider full 为 `133 passed, 2 skipped`；Agent Server full 为 `490 passed, 41 skipped`；Tauri 全量 Rust suite、Clippy、generated-contract drift、Desktop focused Jest/typecheck/lint/static build 通过。两个独立 frozen build 生成相同签名 ZIP SHA-256 `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`，Provider build ID 为 `sha256:d0e33d8004242a10e8348fa3250ebaf5631470ed08a666be9e5b470aa882adae`，八工具 catalog digest 为 `sha256:083c48e74100c7508a34f64eb730953e4650a2f410bb8c13be6475468ef63a94`。公开 fixed HTTPS release 已由真实 Tauri WebView 安装，手动凭据经 Credential Manager 与匿名管道启动 Provider，Agent 显示八个 MCP tools；真实 RFEM `6.14.0013.249` 的八工具读写、计算、脚本、journal/result 与无保存清理均通过。审批卡、故障/重启/端口矩阵和 Windows 文件 trace 仍按 native checklist 单独记录；用户明确豁免干净 Windows 用户或 VM 重装启动，不计为通过。

2026-09-13 signing/restart continuation：新的 repository-external Ed25519 `publisher-v1` 私钥具有当前用户限定 ACL，GitHub Environment secret `PLUGIN_SIGNING_KEY_V1` 已配置；Rust production trust root 与 Python `scripts.sign_catalog` 的固定公开 payload 互操作测试通过。GitHub required-reviewer protection 因当前 repository plan 返回 HTTP 422，不能表述为人工审批保护已配置。Provider 完整 suite 为 `133 passed, 2 skipped`，最终两个自包含构建字节一致，ZIP SHA-256 为 `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`；真实 RFEM `6.14.0013.249` 八工具、无保存清理、真实 Agent `MCPAdapter`/ExecutionGate/transport loss/drain/generation replacement 均通过。Agent 完整 suite 为 `489 passed, 41 skipped`，另有双进程 authenticated FastMCP 隔离测试通过；OpenAPI `--check` 已改为真正的只读字节漂移检查。Tauri `PluginManager` 已串接内置目录选择、签名/下载/安装、精确软件复验、Credential Manager、Provider supervision、Host snapshot/renew/drain、端口重分配与保留/删除配置卸载；串行完整 Cargo suite 通过（3 个 external test ignored），Clippy `-D warnings` 通过。插件 E2E browser fixture 经 Next 16 官方 `turbopack.resolveAlias` 仅在显式 `NEXT_PUBLIC_E2E=1` 构建中替换 Host client；Playwright lifecycle 为 `1 passed`，production static build 随后通过，`out/` 对 fixture label/value、browser token、Provider probe marker 的扫描无命中。生产 catalog 仍为空，workflow/GitHub Release 与真实 Tauri WebView 安装尚未执行。

`tests/minimal_ipc_surface.rs` 的 `mcp_bridge_is_localhost_only_and_debug_only` 还验证 `tauri-plugin-mcp-bridge` 的当前兼容版本、debug-only 注册、`Config::localhost_only()`、`withGlobalTauri` 和 `mcp-bridge:default`。真实 bridge 连接需另行启动 `pnpm run tauri dev`，再由已配置的 `npx -y @hypothesi/tauri-mcp-server` 客户端确认 WebSocket/app connection；本轮已通过该 smoke，并读取 plugin `0.13.0`、backend state、window 和 WebView accessibility snapshot，该证据不等同于 focused Rust test。

## api-server Phase 1

```powershell
cd apps\backend
uv run --frozen pytest tests/unit -q
# 仅当前 shell：maintenance database，例如 .../postgres；绝不写入 .env。
$env:API_SERVER_TEST_ADMIN_URL = '<maintenance PostgreSQL URL>'
uv run --frozen pytest tests/integration -q
Remove-Item Env:API_SERVER_TEST_ADMIN_URL
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

2026-09-12 的 Knowledge Task 13 checkpoint：默认 suite 使用 disposable PostgreSQL 为 `331 passed, 7 skipped`；embedding/cache focused 为 `11 passed`，chunking/coverage 为 `7 passed`，MinerU focused unit/integration 保持 `9 passed`。除 normalization/chunk 边界外，验证 OpenAI batch/order/hash/finite vector、FastEmbed BM25 sorted sparse output、四种独立 OpenRouter visual boundary、429 安全映射、asset/cache integrity、atomic permission-restricted recovery cache、cache 命中零 provider replay 与 vector-name coverage。真实 OpenAI gate `1 passed`；系统 DNS 将 OpenRouter/Hugging Face 解析到 `198.18.0.0/15` 导致首次 live run 为 `1 passed, 5 failed`，随后以 freshly DoH-verified public IP 仅在 pytest process 内固定 resolver、保留官方 hostname/SNI/TLS，OpenRouter `5 passed, 1 deselected`。FastEmbed 本轮下载 gate 未重跑成功，沿用 Task 2 已通过的真实 `Qdrant/bm25` 证据。worker lifespan composition、Qdrant publication、Tauri native picker/WebView 不在该 checkpoint 内。

2026-09-12 的 Knowledge Task 14 checkpoint：默认 suite 使用 disposable PostgreSQL 18 为 `338 passed, 8 skipped`；Qdrant/indexing focused 为 `7 passed`。`ruff format --check src tests`、`ruff check src tests`、mypy（76 source files）、`uv lock --check` 与 api-server `git diff --check` 通过。新增 live indexing test 与既有 Qdrant compatibility suite 在显式 32 MiB HTTP boundary 的 disposable Qdrant 1.19.1 上为 `4 passed`，覆盖 exact schema/index、tenant IDF、partial named vectors、deterministic idempotent upsert、64-point/two-writer envelope、base/version/vector-slot verification 和 scoped delete；随机 test collections 与确切容器均已移除，operator `knowledge` collection 未被操作。worker、PostgreSQL checkpoint/publication、embedding-cache lifecycle 与 deletion journal 仍属于后续 Task 15–16，不能由本 checkpoint 推断为已接通。

2026-09-13 的 Knowledge Task 15 checkpoint：focused state/pipeline/publication set 为 `49 passed`；完整 disposable PostgreSQL 18 suite 为 `391 passed, 8 skipped`，format、Ruff、mypy（80 source files）、lock 与 diff gate 通过。fake-provider/real-PostgreSQL vertical 对 artifacts-saved、normalized、chunked、embedded、qdrant-staged、coverage-verified 六个 commit 后崩溃点逐一恢复，并以两个并发 resume 验证单 job claim；另一个 TestClient integration 证明 server-owned lifespan worker 能接收新文件并后台发布。live embedding 为 `6 passed`。MinerU 19-case recheck 在本机 fake-IP DNS 下全部 CDN 连接失败；仅在 exact-host test resolver 使用 freshly DoH-resolved public IP 后为 `18 passed, 1 failed`，该 JPG 经第二个当前公网地址单独重跑通过。保留官方 hostname/SNI/TLS 且 CDN 请求不带 token；这仍不证明未经覆盖的本机 DNS 可用于生产下载。

2026-09-13 的 Knowledge Task 16 checkpoint：document/base deletion、并发重复请求、活动 ingestion 终止与 staging 清理、Qdrant acknowledgement 后 exact-zero count、partial failure 同 journal 恢复、startup deletion-before-ingestion recovery、精确 version-tree 删除与安全 DTO route 均有 focused test；纳入后的完整 suite 为 `396 passed, 8 skipped`。删除测试只操作 disposable PostgreSQL database、fake vector store 或既有随机 live Qdrant collection，不删除 operator `knowledge` collection。

2026-09-13 的 Knowledge Task 17–20 checkpoint：Tauri knowledge Rust full suite、format/check/Clippy 通过；加入真实 URL 验收发现的 CORS 与 MinerU structured-web 兼容回归后，api-server full suite 为 `407 passed, 8 skipped`，focused middleware/normalize/pipeline 为 `36 passed`，Ruff format/check、mypy（81 source files）与 lock 通过；Desktop full Jest 为 71 suites / 273 tests，TypeScript、全量 lint、受影响文件 Prettier、static build 与 `out/knowledge.html` 通过，deterministic Playwright knowledge flow 为 `1 passed`。完整 `pnpm format:check` 只因未改动的 `apps/desktop/AGENTS.md` 与 `src/lib/backend/lifecycle/__tests__/use-api-server-lifecycle.test.tsx` 失败，没有为本任务改写这些用户所有文件。新增 fake-provider + 真实 disposable PostgreSQL 全管线 E2E 为 `1 passed`，覆盖完整 ZIP/解压 artifact、text/image/table/formula、三 named vectors、安全 projection、atomic publication、restart idempotency 与 verified deletion。显式 live compatibility + E2E 首轮在 fake-IP DNS 下为 `48 passed, 22 failed, 1 skipped`；使用 Google Public DNS 新解析的 official CDN 公网地址，仅在 exact-host/TLS-verifying resolver 内恢复，并声明 Qdrant 官方 32 MiB request limit 后，完整重跑为 `70 passed, 1 skipped`。唯一 skip 是应用 20 文件上限之外的可选 200 文件 vendor characterization。真实 Tauri 已验证原生 picker 取消/选择、冷启动恢复、38 block/19 chunk/21 point 发布、1001 页 PDF 的 6-segment 确认门、文档/待确认文档/知识库删除及 Qdrant 清零。另以 Mihomo `fake-ip-filter` 仅放行合成测试域名的真实 DNS、保持无关域名仍返回 fake-IP，在未放宽 SSRF gate 的条件下从 WebView 提交公开 HTTPS URL；作业发布为 2 block/3 chunk/3 point，Qdrant `text_dense=1536`、`multimodal_dense=768`，随后知识库删除 journal 完成且 live point count 为零。

真实 integration 只在同一 PostgreSQL 18 instance 创建/删除唯一 `api_server_test_*` database，不能对正式 `opendesign` database 做测试迁移或测试写入。真实 Tauri-owned child smoke 是显式 opt-in：先迁移正式 database，再运行完整 test path，随后核对并删除该 smoke 创建的唯一 short-lived intent；不得按宽泛名称删除任何 user record。

```powershell
cd apps\backend
uv run --frozen alembic upgrade head
cd ..\..\desktop\src-tauri
$env:API_SERVER_LIVE_SMOKE = '1'
cargo test api_server::lifecycle::tests::real_api_server_lifecycle_creates_a_safe_workspace_intent -- --ignored --exact --nocapture
Remove-Item Env:API_SERVER_LIVE_SMOKE
```

## 真实 smoke 与文档门禁

真实 `pnpm run tauri dev`、真实 model credential、Tauri WebView 和 RFEM instance 需要单独记录，不由 deterministic E2E 替代。Phase 3 使用 `apps/desktop/tests/e2e/workspace-execution-tauri-checklist.md` 记录隔离 PostgreSQL/data dir、marked OS temp Workspace、安全 hash、测试 Workspace/Thread ID、人工 native picker 边界、两次 run/revision 与零残留；browser fixture 或截图不能替代。文档变更在仓库根执行：

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
```

只把实际运行并通过的命令写成通过；外部服务、端口、资源或凭据缺失必须标记未验证。

## Phase 3 fresh verification（2026-09-11）

- API Server：针对 disposable PostgreSQL 18.6 test instance 的 `uv run --frozen pytest -q` 为 `111 passed, 2 skipped`；`ruff format --check src tests`、`ruff check src tests`、mypy（42 source files）与 `uv lock --check` 通过。测试 fixture 拒绝应用数据库，正式 `opendesign` database 未被测试迁移或写入。
- Agent Server：完整 suite 为 `378 passed, 27 skipped`；另以显式 opt-in 运行 live Phase 3 adapter smoke，为 `1 passed in 55.06s`，finally owner query 为零。项目当前未声明 Ruff/mypy 为 Agent owner gate；一次诊断 overlay 在大量既有文件发现未建立的全仓静态基线，未据此批量改写无关代码。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（library `28 passed, 1 ignored`，integration targets 全部通过）与 `cargo check` 通过。
- Desktop：`pnpm run typecheck`、Jest（44 suites / 186 tests）、全量 lint/format、static build、标准 Playwright（15 passed）与 browser-mode Playwright（4 passed）通过；`out` 中 forbidden fixture/runtime/credential marker count 为 0。
- Real Tauri：普通 `pnpm run tauri dev` 启动真实 API/Agent/model/E2B，使用独立 PostgreSQL database、Tauri app-local private data dir 和带 owner marker 的 OS 临时 Workspace。一次人工 Windows native picker 后，debug MCP bridge 完成两次有界运行；`output.txt` 依次为精确 `42\n`、`43\n`，revision `1 → 2 → 3`，empty/nonempty footer 条件与退出/remote/private-blob cleanup 通过。精确安全证据见 [checklist](../../apps/desktop/tests/e2e/workspace-execution-tauri-checklist.md)。该结果不覆盖 online generation、permission/approval、MCP/RFEM execution 或 installer。

## Phase 4 fresh verification（2026-09-11）

- Agent Server：`uv run python -m pytest -q` 为 `393 passed, 29 skipped`。显式 live structured reviewer 为 `1 passed in 7.41s`；显式 live offline E2B permission + Workspace execution 为 `2 passed in 74.07s`。这两项只在一次性 shell 中读取既有本地凭据，不输出、落盘或注入凭据；E2B fixture 在 `finally` 清理 owned sandbox。
- api-server：对 disposable PostgreSQL database 的 `uv run --frozen pytest -q` 为 `111 passed, 2 skipped`；Ruff format/check、mypy（42 source files）和 `uv lock --check` 通过。测试创建的 database 和 temporary admin role 均在后续零匹配检查前删除。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（`33 passed, 1 ignored`）和 `cargo check` 通过。真实 debug Tauri 使用 test-only DB/data dir、真实 API/Agent child 与 localhost-only MCP bridge；Ask→Auto、restart persistence、Auto→Ask、stale revision conflict 和 disabled Full Access 已通过可见 WebView 验收，且 private test data/database/role 零残留。详见 [Phase 4 checklist](../../apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md)。
- Desktop：typecheck、Jest（`48 suites / 199 tests`）、full lint/format/static build、standard Playwright（`15 passed`）、browser-mode Playwright（`4 passed`）和 approval compatibility（`6 passed`）通过。为维持 browser fail-closed 的产品契约，只有 `NEXT_PUBLIC_E2E=1` 的 deterministic fixture 使用 process-local in-memory permission profile；普通 browser development 不接入 profile control client。
- 该验证仅证明 Phase 4 Ask/Auto 后端 gate 与 selector control path 已接通。Approval Card/user resume（Phase 6）、online generation/Full Access transition（Phase 5）和 MCP/RFEM production execution 仍未实现。

## Phase 5 fresh verification（2026-09-12）

- Agent Server：完整 suite 为 `422 passed, 30 skipped`；显式 live offline/online E2B 与 permission gate 为 `3 passed in 123.30s`，独立 live structured reviewer 为 `1 passed in 6.75s`。live test 使用一次性凭据开关和 test-owned resources，finally cleanup 后没有残留资源。
- api-server：针对单独 disposable PostgreSQL test instance 的 full suite 为 `111 passed, 2 skipped, 2 warnings`；`ruff format --check src tests`、`ruff check src tests`、mypy 与 `uv lock --check` 通过，测试容器/数据库随后移除。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（`33 passed, 1 ignored`）和 `cargo check` 通过。真实 debug WebView 另通过 [Phase 5 checklist](../../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md) 记录 Full warning/Cancel 零 mutation、online E2B Workspace+HTTPS、eager-kill、同一 Workspace 的第二次 generation、restart persistence 与 Full→Ask。
- Desktop：`pnpm run typecheck`、Jest（`50 suites / 206 tests`）、`pnpm run lint`、production build、标准 Playwright（`16 passed`）、browser-mode Playwright（`5 passed`）和 approval compatibility（`6 passed`）通过。受影响的源码、测试与 Phase 5 checklist 均通过 targeted Prettier；全量 `pnpm run format:check` 只因未改动的 `apps/desktop/AGENTS.md` 失败，未改写该说明文件。
- Real Tauri 的 busy transition 未强制，因为验收 harness 没有 production-safe lease hook；deterministic integration tests 覆盖该边界。没有注入 production bypass，online generation 在 run 完成与退出 Full Access 后均由 lifecycle kill-confirm，最终 test-owned E2B/database/temp workspace/port/child/app-private residue 为零。Approval Card/user resume、MCP/RFEM production execution、Windows host execution 与 installer 仍未验证或未实现。

## Phase 2 fresh verification（2026-09-10）

- PostgreSQL：operator-managed container `postgres_opendesign` 在 `127.0.0.1:5432` 运行；`alembic upgrade head` 成功，服务器版本为 PostgreSQL 18.6；自动化测试未创建业务 smoke Workspace。
- API Server：`uv run --frozen pytest tests/integration -q` 为 `11 passed`；`uv run --frozen pytest -q` 为 `55 passed`；Ruff format/check、mypy（36 source files）和 `uv lock --check` 均通过。
- Agent Server：完整 `uv run python -m pytest -q` 为 `296 passed, 12 skipped`；Windows process-tree focused regression 为 `4 passed`。此前父进程提前退出的收集竞态已修复；没有把 skipped live E2B 当成通过。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（Rust library `28 passed, 1 ignored`，integration targets 通过）和 `cargo check` 均通过；`pnpm tauri build --no-bundle` 生成 `src-tauri/target/release/OpenDesign.exe`。Windows child environment 显式启用 Python UTF-8 mode，以消除中文 locale 下读取 Agent UTF-8 resource 的启动失败。
- Desktop：`pnpm run typecheck`、`pnpm test`（`42 suites, 159 tests passed`）、全量 `pnpm run lint`、`pnpm run format:check`、`pnpm run build` 与 `pnpm run test:e2e:browser`（`3 passed`）通过。移除暂不考虑的 public-resource 用例后，标准 `pnpm run test:e2e` 共运行 14 条，为 `13 passed, 1 failed`；唯一失败是未被 Phase 2 修改的既有 model-selector 重复文本断言。
- 真实 Tauri dev 已观察到 Next、API child、Agent child 按顺序 ready，且 Agent custom auth 加载。Gate 12 的原生 picker secrecy、可见 create/link/New/sidebar/relink/disabled-Send 操作、直接 forged run 和重启幂等性尚未取得 operator 的可见交互结果，因此标记 `UNVERIFIED`，不宣称 Phase 2 全量 `GO`。
- 后续 Tauri MCP 可见性复核确认 `WorkspacePreflightBar` 只嵌入初始空 Thread 的白色 Composer 下方，作为不带边框和阴影的低强调承托层；对话开始后不再显示该 footer。选择 linked Workspace `新建文件夹` 后显示“本地关联”，不可操作状态不再输出可见文字，Send 仍通过无障碍说明提供当前执行环境不可发送的原因。linked create 不再要求额外项目名称，managed create 仍要求项目名称。全量 `pnpm run format:check` 仅因未改动的 `src/AGENTS.md` 报格式问题，受影响文件的 Prettier 检查通过。该复核不替代 Gate 12 对 native picker secrecy、完整 create/link/relink 持久化、重启幂等、直接 forged run 和真实 send 的验证。
- Workspace Combobox 与一次性 Thread Workspace 迁移清理复核：Desktop `pnpm run typecheck`、`pnpm run build`、全量 Jest（41 suites / 156 tests）及受影响文件 ESLint/Prettier 通过；全量 ESLint 两分多钟无输出后中断，未取得结论。Agent full 为 `296 passed, 11 skipped`；API full 为 `44 passed, 10 skipped`，PostgreSQL integration 因本轮未提供 shell-only `API_SERVER_TEST_ADMIN_URL` 而跳过；Tauri fmt、Clippy、test（library `24 passed, 1 ignored`，integration targets 通过）与 check 通过。真实浏览器验证弹层等待 3 秒仍展开，滚动区 `clientHeight=144`、`scrollHeight=196`、`overflow-y=auto`，选中第 4 项后仍保持 index 3，Escape 关闭且无页面错误。

## Phase 0–6 final audit（2026-09-14）

- Agent Server：`uv run --frozen python -m pytest -q` 为 `490 passed, 41 skipped, 1 warning`。
- api-server：`pwsh -NoProfile -File tests/support/run_phase6_database_tests.ps1 -ApiServer` 在唯一 disposable PostgreSQL test container/database 上为 `407 passed, 8 skipped, 2 warnings`；测试资源清理后仅 operator 原有容器继续运行。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test` 与 `cargo check` 通过。
- Desktop：typecheck、Jest `71 suites / 276 tests`、lint、static build、standard Playwright `27/27`、browser-mode Playwright `15/15` 与 approval compatibility `6/6` 通过。
- Phase 2 Gate 12 使用 2026-09-11 Phase 3 real Tauri checklist 的 native picker、linked Workspace、preflight 与 real send 证据完成收口；不改写 2026-09-10 当时未观察到这些交互的事实。
- Phase 5 使用 2026-09-12 live offline+online E2B/reviewer 与 real Tauri checklist 完成外部收口；本轮不重复创建 billable resource。真实 busy transition 因没有 production-safe lease hook，按原计划由 deterministic integration 覆盖且未注入 production bypass。

该审计证明原 Spec Phase 0–6 的开发环境完成状态；它不替代 production packaging/installer、clean-machine、任意硬杀 durability 或各 Provider 的独立发布验收。

### 子智能体只读侧栏专项

Desktop 运行 `pnpm exec jest --runInBand --runTestsByPath src/features/chat/components/__tests__/task-index.test.tsx src/features/chat/components/__tests__/readonly-transcript.test.tsx src/features/chat/components/sidepanel/__tests__/sidepanel-context.test.tsx`，并验证相邻 Run Activity、ChatHeader 与 route tests。`pnpm run test:e2e:knowledge` 明确收集 `knowledge-subagent.spec.ts` 和 `subagent-sidebar.spec.ts`，单 worker；默认 E2E 排除两者。可通过 `E2E_FRONTEND_PORT`、`NEXT_DIST_DIR`、`E2E_OUTPUT_DIR` 使用自有前端端口／缓存／结果目录，不能复用其他任务进程。字体响应替身只能作为浏览器结构 fixture，不能证明原字体或原生 WebView 渲染。

Agent focused tests 包括 `test_run_activity.py`、`test_subagent_concurrency.py`、知识 tool/client/limits/visuals/definition/publication/fixture 以及 run-request 防伪。`tests/evals/test_knowledge_retrieval_eval.py` 核对父任务证据包中的类型化位置、引文和所需视觉引用。`answer_correctness` 与 `answer_relevance` 仍是字面匹配。生成器 `node scripts/generate-presentation-contracts.mjs --check` 在 Desktop 执行，由 Agent Server 导出当前展示合同。

API `uv run --frozen pytest -q tests/evaluation/knowledge_retrieval` 默认使用离线数据。显式设置 `KNOWLEDGE_EVAL_LIVE_DATA_ROOT` 为已发布手册的知识资产根后，可运行 `uv run --frozen pytest -q -s tests/evaluation/knowledge_retrieval/test_context_quality.py -k live`。此测试核对来源摘要和精读锚点，分组比较各召回通道、RRF/DBSF 在 50/100/200 候选下的召回、重排前后顺序及 Provider 用量。`KNOWLEDGE_EVAL_CASE` 可选择一个 gold ID 复现问题。真实手册、合成格式评测和桌面父子交付分别记录；生产延迟和跨文档泛化需要独立数据。

本次开发验收固定现有 RRF 配置。每个候选通道最多 50 条，表示融合最多 100 条，重排最多 50 条且总预算 12 秒。默认摄取和 MinerU 并发各为 2，Qdrant recall 并发上限为 8。单书开发验收的 API 搜索 P95 目标为 45 秒，与 Agent 调用超时一致。最新一轮 12 个样本搜索为 14–33 秒。另一次矩阵中有一例耗时 48.5 秒，部署容量验收需要单独采样。

### 子智能体历史与进程重启回归

在 `apps/backend` 运行 `uv run python -m pytest -q tests/integration/agent/test_subagent_process_restart.py tests/agent/test_task_sessions.py tests/agent/test_task_session_auth.py tests/agent/test_run_activity.py`。集成测试使用独立临时目录与动态 loopback port，实际停止第一个 Agent Server 并启动第二个进程，比较成功／失败／取消后的原始时间、状态及任务提示、工具消息和最终答案。模型和工具均为确定性 fixture，无付费模型调用。dev runtime 落盘等待与断电持久性不是同一验证。

Desktop 对应 focused tests 为 `task-index.test.tsx`、`scoped-task-read.test.tsx`、`task-presentation.test.tsx` 和 `run-activity-presentation.test.tsx`；`subagent-sidebar.spec.ts` 覆盖只读展示、刷新、跨轮次及并发调用隔离。浏览器刷新不能替代上述 Server 进程重启回归。

### 插件与技能统一目录

`pnpm exec playwright test tests/e2e/plugin-management.spec.ts` 使用明确的 test-only plugin adapter；四种窗口尺寸及浅/深主题、菜单、焦点、取消、设置与工具权限测试均为浏览器证据。它不证明原生文件下载清理、Credential Manager 或真实 RFEM/Rhino 连接。Rust `plugin_skill_operations`、`plugin_installer`、`plugin_maintenance`、`plugin_download` 和 manager fixtures 分别覆盖签名事务、取消、恢复与默认停用。需要运行状态的 fixture 必须显式启用，不能依赖安装副作用。资源有限时使用自有 CARGO_TARGET_DIR、`-j 1`，不得停止用户的 Desktop。

本轮原生 WebView 的隔离安装/取消、缩放和真实软件连接结果以 RFEM/Rhino checklist 中新增的目录验收区为准；历史原生记录不可自动继承为新 UI 验收。全量门禁中的无关失败与忽略项需独立记录。

2026-11-03 自动验证：Rust 库测试 309 passed / 20 ignored，41 个集成 target 合计 270 passed / 13 ignored，doc test 0；fmt、all-target clippy 与 check 通过。Desktop 静态导出、类型/生成契约检查通过；全量 Jest 794 passed / 1 failed，失败是既有 Conversation layout 缺少 SidePanelProvider；全量格式检查剩六个聊天/tsconfig 文件，全量 lint 为零错误、四个既有警告。标准 Playwright 的一次全量为 81 passed / 6 failed / 3 skipped；其中两个旧技能入口测试已迁移并定向通过，剩余四项涉及聊天、引用和知识库拖动。插件/技能最终定向 25 passed，覆盖两类市场、主题/窄屏/缩放、菜单层级、共享 Toast、缓存、取消、更新失败、权限隔离与可信上传；这些结果及未完成的原生项目不与上述全量数字混计。

同日原生补验从 API Server 本地 `.env` 的 loopback PostgreSQL 配置在 helper 内存中派生 maintenance 连接，仅创建、迁移及删除独立 `api_server_test_<uuid>`；未使用业务库。以独立 app identifier/data 启动真实 API/Agent 和当前生产静态导出，完成官方 RFEM 0.1.3（171,802,422 bytes）的取消清理、完整签名安装、默认停用、正常退出／重启不重放，以及 Windows picker 的取消、静态技能预览／显式信任／启停／卸载。导入和卸载未刷新共享目录的原生反例补为两项 RED→GREEN；对应组件／lifecycle focused Jest 36 passed。生产前端重新构建，native helper 使用相对 `frontendDist` 指向该次自有静态输出，不能误用旧 `out/`。只执行官方 WebView zoom 的 100%／125%／150%（无横向溢出），未改变系统 DPI。Key presence 未配置，且 slot 不按 app identifier 隔离，故不写假 Key；配置后空保存、旧版跨版本更新取消、硬杀和真实工程连接仍按各自 checklist 保留限制。

Windows Agent 测试进程的 loopback 端口由 [test helper](../../apps/backend/tests/support/agent_server_process.py)选择：只读查询当前 TCP dynamic／excluded ranges，排除这些候选并使用 exclusive bind／listen 探测，避开出站临时端口和已有 listener。CLI 仍只接受端口号，探测关闭到子进程 bind 之间不保证原子交接；真实 bind／readiness 失败继续直接暴露，不通过自动重启、放宽超时或修改 Windows 设置掩盖。跨平台及 Windows 分支验证见[端口测试](../../apps/backend/tests/settings/test_agent_server_process_ports.py)。

## 内置联网 Search/Fetch

统一工具预算与上下文专项在 Agent Server 运行 `uv run python -m pytest -q tests/agent/test_context_tokens.py tests/agent/test_tool_result_budget.py tests/agent/test_run_activity.py tests/agent/test_web_tool_client.py tests/agent/test_web_approval.py tests/agent/test_web_dispatch.py`。Desktop 运行 `pnpm test context-usage.test.tsx run-activity-presentation.test.tsx web-tool-contract.test.ts web-read-tool-ui.test.tsx composer-web-access.test.tsx`，并用现有生成契约检查对账。实际 Windows WebView 操作与剩余项记录在 [Tauri MCP 联网验收清单](../../apps/desktop/tests/e2e/web-search-tauri-checklist.md)。

本次收尾按用户要求仅运行工具、门禁、Runtime Context、请求与恢复边界的相关测试，以及 Desktop 的菜单、配置和结果展示测试。仓库通用的完整 suite 命令仍见前文；本轮不再运行，不能用单次工具调用或相关测试结果宣称全量通过。

真实 HTTP/SDK 与浏览器使用 Agent 自有解释器和受控入口：

```powershell
.\.venv\Scripts\python.exe -m tests.support.run_web_tools_hermetic --phase isolation
.\.venv\Scripts\python.exe -m tests.support.run_web_tools_hermetic --phase boundary
.\.venv\Scripts\python.exe -m tests.support.run_web_tools_hermetic --phase acceptance
.\.venv\Scripts\python.exe -m tests.support.run_web_tools_hermetic --phase browser
```

需要本机 Docker 和已缓存的 postgres:18。入口固定测试目标，创建一次性 loopback/tmpfs 容器，使用临时 cwd、显式环境、Python 路径限制与 Windows Job；这不是 OS 网络沙箱。只清理本次容器和已确认停止的进程/目录。数据库管理 URL 不进入 Agent/Frontend。默认直接收集该集成模块会跳过并提示受控入口，不把跳过计作通过。浏览器使用真实 SDK/runtime/UI，截图和脱敏 trace 存仓库外；不证明真实 Provider 或 Tauri。

新联网浏览器入口使用当前 Next 默认 Turbopack、独立 tsconfig 和构建目录，清理时在 Windows Job 归零后恢复本次生成的 next-env。此选择用于避开本机 Webpack 开发脚本发送阶段的内存/进程退出；既有其他 responses 验收命令保持 Webpack。

Windows 资源紧张时顺序执行完整 Agent suite、构建和浏览器 suite；测试子进程使用 `OPENBLAS_NUM_THREADS=1`、`OMP_NUM_THREADS=1`、`MKL_NUM_THREADS=1`，浏览器构建限制 Node heap 与 Rayon 线程。资源分配失败和 Docker 接口不可用单列为环境限制，不能写作产品通过，也不得停止其他任务的服务来换取门禁结果。

官方 Python SDK 恢复的 `raise_error` 仅允许严格布尔；取消仅支持空正文及锁定 SDK 的精确中性 null 形式，其他状态/config/update/goto 不被扩展。官方文件式 Auth 与规范导入共享单一请求 ContextVar。协议层复制到 Context 的 Thread ID 必须匹配鉴权 Thread；编辑重发的 checkpoint ID 必须是规范 UUID 且与原 config 一致，交由框架继续校验检查点归属，不能作为应用 Runtime Context 字段接受。

`tests/live/test_web_tools.py` 默认跳过。显式 `RUN_WEB_SEARCH_LIVE_TESTS=1` 并配置已有官方搜索 Key 后，单次完整运行最多两次 Search、两次 Fetch，包含代码与可用续页检查，不自动重试。真实双主模型联合验收还要求 `RUN_WEB_AGENT_LIVE_TESTS=1` 和相应主模型配置，必须另记实际审批、搜索、正文与引用证据；本轮未执行，服务组件检查不能替代联合验收。原生步骤见 [Tauri 清单](../../apps/desktop/tests/e2e/web-search-tauri-checklist.md)。

2026-11-07 收尾遵循用户“仅本次相关测试”的要求：Agent 十二个相关文件 337 passed / 1 beta warning，Desktop 七套 72 passed，组件 live 3 skipped。早前 Agent 全量 1575 passed / 69 skipped / 3 setup errors，错误为 Windows 测试进程树捕获；标准浏览器全量 145 passed / 3 failed / 5 skipped，失败为未改动的引用交互与 Toast 用例。全量未通过，不再重跑或改动并行任务；最终五个相关标准浏览器场景通过，付费 Provider 与原生验收仍未执行。
