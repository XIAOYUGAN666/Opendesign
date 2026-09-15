# Knowledge Ingestion Recovery and Source-Page Evidence Spec

状态：2026-09-15 用户已批准的目标设计；实现状态仍以代码和新近测试为准。

## 问题与目标

真实胶合木手册的 MinerU 云解析返回九个无正文、无资产的 table boundary，现有 coverage gate 正确拒绝发布；但失败成为 terminal，且同源 SHA 去重阻碍重处理。仅检查 MinerU 返回的 block 也无法发现完全遗漏的 PDF 页内容。目标是让每份工程 PDF 自动保留可定位到原页的视觉证据，在云解析缺口时有界地自动恢复，不需要用户挑页或安装本地模型，同时不把页图冒充已提取的语义文本。

## 事实源与所有权

原始 PDF bytes/页序是事实源。MinerU ZIP、按页恢复 ZIP、PDF renderer 图像、coverage audit 是按 parser/index revision 保存的不可变派生产物。PostgreSQL 拥有 source version、processing revision、attempt、quality、current-index switch；Qdrant 只存 scoped 可重建向量与安全 asset reference。API Server 独占这些操作。Agent Server 子代理只通过现有 authenticated internal search route 读取安全 evidence；Desktop 只消费 public job/quality DTO 和既有 LangGraph 子代理流。

## 摄取与恢复序列

1. Intake 保持现有 signature、size、source SHA、segment/core-owner/page-map 校验。PDF page-count 与每页原始来源建立独立 page ledger；每页图像的原 PDF SHA、1-based PDF page、renderer policy、bytes SHA、尺寸和 artifact reference 可验证。不能只依据 MinerU 返回的 block 推断页完整性。页数、像素、总字节和图像调用预算都由 server 固定；预算超限进入安全 `action_required`，不默默跳过页。
2. 全文/segment MinerU v4 `vlm` 解析仍为语义主路径。其 raw ZIP 和 raw block hash 不可改写。对空 table/formula/image 或页账本与 MinerU 输出不一致的缺口生成 deficit report，区分 `provider_empty_boundary` 和 `source_page_unobserved`。
3. 对具体有缺口的原始 PDF 页，以固定最大页数/轮数/等待时间/费用预算自动提交隔离单页到 MinerU Precision API。SDK 的 `pages`/`FileParam.pages` 与 API `page_ranges` 是官方能力；采用隔离单页 PDF 保证 `page_idx=0` 映射明确，并使用独立 `data_id`，避免错误命中原全文任务。失败的恢复内容保留为审计记录；成功解析仅以独立 recovery artifact/normalized projection 补缺，不覆盖原 provider raw。
4. 云恢复仍不提供文本或 asset 时，用固定、版本化的 PDF renderer 产生该原页或有可信 bbox 的裁剪页图，标记 `source_visual`。此图不是 OCR、不是人工表格 transcription，不可合成表格单元格或规范数值。完整页图为所有工程 PDF 提供可检索视觉地板；针对缺口的裁剪图可提高检索精度。图像及其 SHA 存于私有 artifact store，Qdrant points 只携带 scoped payload 与 multimodal embedding。
5. Coverage gate 分别验证 provider boundary 原始 SHA/归属、page ledger 每一 core 页的图像归属、recovery 图像 bytes/point/vector、tenant/version snapshot 和完整 Qdrant acknowledgement。质量结果为 `semantic_complete`、`source_visual_only` 或 `unresolved`。`source_visual_only` 允许发布，但 public DTO/Agent evidence 必须揭示局限；`unresolved` 不发布。不因视觉地板而放宽其他非空 provider boundary 的 coverage。
6. 同一 PDF source SHA 可创建新的 processing revision/attempt，保留旧 revision 与索引，成功且质量符合策略后 PostgreSQL 原子切换 current index。恢复 checkpoint、bounded retries 和 cleanup 可重入；错误 owner/category 保留。普通重复上传不无条件产生重复版本。

## 检索、子代理和 UI

API search 对视觉 evidence 给出 `evidence_mode=semantic|source_visual`、PDF 页码、可用图像和安全 limitation，exact current-revision snapshot 不混合。子代理构造仍只在 `knowledge_researcher/`，工具参数仍只有 `query`；Luna 可读取当前 model call 的临时 image blocks，但对看不清的原页必须 abstain，对视觉读出的数值不得宣称已有 MinerU 语义提取。Parent citation validator 不被绕过。Desktop 知识库列表显示自动恢复进度及发布质量/局限，聊天子代理仍属于 parent AI message 的 `task` 部位，不另开消息或假装普通 tool。

## 非目标与验收

不升级 `deepagents`，不使用 Neo4j，不让 Agent/Frontend 直连 Qdrant，不安装 MinerU 本地模型，不让任意用户调整 provider/API/collection filter，不覆盖原 raw ZIP，不下载代表性文档之外的数据集。验收分 deterministic fake-provider/真实临时 PostgreSQL、opt-in MinerU/Qdrant/Luna、Desktop browser、真实 Tauri WebView 与 production-like 多故障恢复；前一类不证明后一类。至少用 GB 55001-2021 和胶合木 2025 的页级 gold cases 证明视觉缺口可命中且引用不越界；云端再次漏表时应允许有提示的视觉证据，不允许编造表格正文。

## 官方能力依据

- [MinerU Precision API v4](https://mineru.net/doc/docs/index_en/)：`page_ranges`、table/formula 开关、异步 submit/poll。
- [MinerU Python SDK](https://github.com/opendatalab/MinerU-Ecosystem/blob/main/sdk/python/README.md)：`pages` 和 `FileParam.pages`。
- [MinerU 输出说明](https://opendatalab.github.io/MinerU/reference/output_files/)：0-based `page_idx` 和结构/asset 输出。
- [Qdrant multimodal search](https://qdrant.tech/documentation/tutorials-basics/multimodal-search/)：图像/文本可共享兼容 embedding 空间；产品的视觉地板与质量门禁是本 Spec 的工程推论，不是 Qdrant 内建摄取功能。
- [pypdfium2 Python API](https://pypdfium2-team.github.io/pypdfium2/python_api.html)：确定性原 PDF 页 rasterization。
