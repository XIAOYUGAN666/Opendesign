from __future__ import annotations

from typing import Any


class EvalAssertionError(AssertionError):
    pass


TraceAssertionError = EvalAssertionError


def assert_output_matches_case(case: Any, output: Any) -> None:
    failures = output_failures(case, output)
    if failures:
        raise EvalAssertionError("; ".join(failures))


def output_failures(case: Any, output: Any) -> list[str]:
    text = _output_text(output).lower()
    expected = case.expected
    failures: list[str] = []

    for token in expected.must_include:
        if token.lower() not in text:
            failures.append(f"must_include: missing {token!r}")

    for token in expected.must_not_include:
        if token.lower() in text:
            failures.append(f"must_not_include: observed {token!r}")

    return failures


def _output_text(output: Any) -> str:
    if isinstance(output, str):
        return output
    if isinstance(output, dict):
        return "\n".join(f"{key}: {value}" for key, value in sorted(output.items()))
    return str(output)
