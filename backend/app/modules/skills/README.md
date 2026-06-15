# Skills

**职责：** Skill 目录、版本、来源、工作区安装关系和发布元数据。

**禁止：** 不自行实现 `load_skill`；运行时加载由 Deep Agents SkillsMiddleware 完成。

**依赖：** 可依赖存储、marketplace 的公开 service 和 `app.platform`。

**启用条件：** 支持用户安装、更新或发布技能时实现。

