# Markdown Frontmatter Header Template

本模板定义 OpenDesign 项目中所有正式 Markdown 文档头部的 YAML Frontmatter 格式。

```yaml
---
title: "文档标题"
owner: "architecture-team | desktop-team | agent-team | mcp-team"
status: "active | draft | deprecated"
ssot_level: "primary | secondary | background | template"
last_updated: "YYYY-MM-DD"
---
```

## 字段说明

- `title`: 文档的简洁中文名称。
- `owner`: 文档的所有权团队或模块维护者。
- `status`:
  - `active`: 当前生效的正式文档。
  - `draft`: 草稿或讨论中文档。
  - `deprecated`: 已废弃但尚未清理的文档。
- `ssot_level`:
  - `primary`: 最高优先级单一事实源（如产品定位 `PRODUCT_POSITIONING.md`、核心循环架构 `windows-desktop-agent-core-loop.md`）。
  - `secondary`: 补充或子系统架构/开发测试指南（如 `DEVELOPMENT_TESTING.md`）。
  - `background`: 阶段性 Specs、Plans、历史会议记录或背景参考。
  - `template`: 规范模板。
- `last_updated`: 最近更新日期。
