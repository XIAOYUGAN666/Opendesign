# Accounts

**职责：** 用户、组织、工作区、成员关系、角色和平台 API Key。

**禁止：** 不保存 LangGraph thread/run 权限状态，不实现具体业务模块权限。

**依赖：** 只能依赖 `app.integrations` 和 `app.platform`。

**启用条件：** 接入登录、团队空间或云端租户隔离时添加 `models.py`、`service.py` 和 `repository.py`。

