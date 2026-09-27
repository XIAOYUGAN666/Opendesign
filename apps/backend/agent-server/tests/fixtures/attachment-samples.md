# 附件合成 PDF

`attachment-synthetic.pdf` 由 API dev dependency reportlab 的 `Canvas(invariant=1)` 生成，仅包含 `Attachment verification value: 731`，没有用户数据。

SHA-256：`e9025609ed7c09cbd0228a4d88ac3dd7265d5a2ab834013cccec7170cf228934`。

`tests/live/test_chat_attachments.py` 在明确 opt-in 时发送该 PDF 和标准库生成的蓝色 PNG，校验模型真实输入能力；不把 profile 声明本身当作 live evidence。
