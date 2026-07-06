# Issue tracker：GitHub

本仓库的 issues 和 PRD 存放在 GitHub Issues。相关工程技能执行 issue 操作时应使用 `gh` CLI。

## 仓库

- GitHub 仓库：`XIAOYUGAN666/Opendesign`
- 在仓库 clone 内运行 `gh` 命令时，仓库上下文由 `git remote -v` 自动推断。

## 常用操作

- 创建 issue：`gh issue create --title "..." --body "..."`
- 读取 issue：`gh issue view <number> --comments`
- 列出 issue：`gh issue list --state open --json number,title,body,labels,comments`
- 评论 issue：`gh issue comment <number> --body "..."`
- 添加标签：`gh issue edit <number> --add-label "..."`
- 移除标签：`gh issue edit <number> --remove-label "..."`
- 关闭 issue：`gh issue close <number> --comment "..."`

多行正文应使用 heredoc 或等价方式传入，避免 shell quoting 破坏 Markdown 内容。

## PR 是否作为 triage 请求入口

**PRs as a request surface：no。**

外部 PR 当前不纳入 `triage` 技能的请求队列。也就是说，`triage` 默认只处理 GitHub Issues，不主动把外部贡献者提交的 PR 当作需求请求来评估。

如果未来改为 `yes`，再使用 `gh pr view`、`gh pr list`、`gh pr comment`、`gh pr edit`、`gh pr close` 等命令，并只纳入外部作者的 PR；协作者、成员或所有者自己的进行中 PR 不应被当作请求入口。

## 技能语义

当技能要求“publish to the issue tracker”时，创建 GitHub issue。

当技能要求“fetch the relevant ticket”时，运行：

```powershell
gh issue view <number> --comments
```

## Wayfinding 约定

如果使用 wayfinding 工作流：

- map 是一个带有 `wayfinder:map` 标签的 GitHub issue，用来记录 notes、decisions-so-far 和未澄清区域。
- child ticket 是普通 GitHub issue，按任务类型使用 `wayfinder:<type>` 标签，例如 `wayfinder:research`、`wayfinder:prototype`、`wayfinder:grilling`、`wayfinder:task`。
- 如果 GitHub sub-issues 可用，child ticket 应作为 map 的子 issue；否则在 map 正文任务列表中链接 child ticket，并在 child ticket 正文顶部写明 `Part of #<map>`。
- blocking 优先使用 GitHub 原生 issue dependencies；不可用时，在 child ticket 正文顶部用 `Blocked by: #<n>, #<n>` 表示。
- claim ticket 时使用 `gh issue edit <n> --add-assignee @me`。
- resolve ticket 时先评论结果，再关闭 issue，并把必要的上下文链接补回 map。
