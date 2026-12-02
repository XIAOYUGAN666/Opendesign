# ADR 0006  应用默认权限

状态：由 [ADR 0021](0021-local-execution-and-permission-profiles.md) 更新。

应用默认权限由 Agent 持有。对话可单独选择档位，首轮在服务器确认对话选择后开始。每轮冻结实际档位、目录绑定与规则。运行中修改设置时，当前轮沿用冻结值。
