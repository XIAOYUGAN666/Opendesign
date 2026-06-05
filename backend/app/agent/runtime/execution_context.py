from __future__ import annotations

from pathlib import Path
from typing import Any

from app.agent.tools.hooks import ToolHookContext, ToolHookResult

_CWD_ARG_NAMES = ("cwd", "working_directory")


class ExecutionCwdHook:
    def pre_tool_use(self, context: ToolHookContext) -> ToolHookResult | None:
        cwd = self._execution_cwd(context.state)
        if cwd is None:
            return None

        args = dict(context.args)
        target_arg = self._cwd_arg_name(context, args)
        if target_arg is None:
            return None
        if args.get(target_arg) == cwd:
            return None

        args[target_arg] = cwd
        return ToolHookResult(updated_args=args)

    def _execution_cwd(self, state: Any) -> str | None:
        if not isinstance(state, dict):
            return None
        raw = state.get("execution_cwd")
        if raw is None:
            return None
        text = str(raw).strip()
        if not text:
            return None
        return str(Path(text))

    def _cwd_arg_name(self, context: ToolHookContext, args: dict[str, Any]) -> str | None:
        for arg_name in _CWD_ARG_NAMES:
            if arg_name in args:
                return arg_name

        tool = None
        if context.descriptor is not None:
            tool = getattr(context.descriptor, "tool", None)
            if isinstance(context.descriptor, dict):
                tool = context.descriptor.get("tool", tool)
        tool_args = getattr(tool, "args", None)
        if isinstance(tool_args, dict):
            for arg_name in _CWD_ARG_NAMES:
                if arg_name in tool_args:
                    return arg_name
        return None
