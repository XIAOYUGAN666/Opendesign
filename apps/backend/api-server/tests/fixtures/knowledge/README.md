# Knowledge test fixtures

本目录只保存无敏感、可重放的合成输入与确定性边界数据。fixture 不得包含用户文档、真实路径、provider 响应、presigned URL、credential、向量或生产 collection/database 标识。

- `chunk-cases.json`：规范化文本的确定性分块边界。
- `mineru-boundaries.json`：MinerU 内容类型、页归属与安全投影边界。
- `mineru-content-types.json`：16 个核定顶层 producer 类型到应用七类，包含纯图、空识别文字、复杂表格和辅助类型；caption/footnote 归父内容，不重复分类。`classification.py` 是唯一映射，七类是应用 payload，不是 Qdrant 原生枚举。
- `fixture-manifest.json` 记录资格范围。Desktop 的共享 `tests/e2e/fixtures/knowledge.ts` 及三页 PDF 只证明界面/交互，不证明在线 MinerU 已产出全部 16 类。
- `test_knowledge_e2e.py` 在 pytest 临时目录内即时生成 PDF、ZIP、图片 bytes 和 fake provider 结果；这些运行产物不写回本目录。

真实 provider/store compatibility test 由 `tests/compatibility/knowledge` 拥有，必须显式启用 live flag，并只清理测试创建的随机资源。fake-provider 全管线测试证明 orchestration、artifact、coverage、publication 与 deletion，不证明云服务或真实 Qdrant 可用性。
