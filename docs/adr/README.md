# Architecture Decision Records

本目录存放 OpenDesign 的系统级 ADR（Architecture Decision Record）。

ADR 用来记录已经形成的架构决策、关键取舍和不容易从代码直接看出的约束。它不是需求列表、实现计划或 changelog。

## 命名

ADR 文件使用递增编号：

```txt
0001-short-title.md
0002-short-title.md
```

## 格式

最小格式：

```markdown
# Short title

1-3 句话说明上下文、决定和原因。
```

只有在确实有价值时才添加可选章节，例如 `Status`、`Considered Options` 或 `Consequences`。

## 何时创建

只有同时满足以下条件时才创建 ADR：

- 决策回退成本较高。
- 未来读者不看背景会疑惑为什么这样做。
- 存在真实取舍，而不是显而易见的实现步骤。

当前架构事实仍以 `docs/architecture/windows-desktop-agent-core-loop.md`、`docs/current-architecture.md`、相关 `docs/architecture/*.md` 和当前代码为准；ADR 与它们冲突时，应更新 ADR 或记录 superseded 决策。
