# 聊天附件合成样本

`tests/unit/modules/attachments/test_markitdown_conversion.py` 在内存中用官方 python-docx、python-pptx、openpyxl、xlwt、reportlab 生成 DOCX/PPTX/XLSX/XLS/PDF；标准 ZIP 仅用于构造最小 EPUB 测试输入。HTML 直接使用已知 UTF-8 文本。没有用户文件或外部工程资料。

断言包含 `attachment-known-value-314159`、中文结构说明及实际格式转换。混合 PDF 测试同时含文本页与纯图像页，验证“不做 OCR”；Excel 使用未缓存公式，验证“不重算公式”。这些样本每次由测试生成，不用二进制文件 hash 代替内容断言。

`tests/integration/test_attachment_extraction.py` 使用真实 PostgreSQL 与受限 Docker worker；`test_attachment_cross_service_http.py` 启动真实 loopback HTTP，并在 Agent Server 自己的 uv 环境执行生成契约 client 和官方 `read_file`。浏览器 UI 的 HTTP double 不替代这些测试。
