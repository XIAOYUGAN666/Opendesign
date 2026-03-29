import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "http://127.0.0.1:8000/api/agent"
HEADERS = {
    "Authorization": "Bearer dev-local-key",
    "X-Tenant-Id": "opendesign-prod",
    "X-Client-Id": "web-console",
    "X-User-Id": "owner-e2e",
    "Content-Type": "application/json",
}


def request_json(method: str, path: str, payload=None, timeout: int = 60):
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method=method)
    for key, value in HEADERS.items():
        req.add_header(key, value)

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode(), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = {}
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except Exception:
            body = {"error": str(exc)}
        return exc.code, body


def run() -> tuple[dict, list[dict]]:
    rounds: list[dict] = []
    all_start = time.time()

    for i in range(1, 31):
        round_start = time.time()
        session_id = f"t055_real_{int(round_start)}_{i}"

        execute_status, execute_payload = request_json(
            "POST",
            "/execute",
            payload={
                "input_prompt": f"第{i}轮真实验证：请输出一句结构设计建议，20字以内。",
                "model_profile": "openai:gpt-5-nano-2025-08-07",
                "context": {"session_id": session_id},
            },
            timeout=120,
        )

        task_id = execute_payload.get("task_id") if execute_status == 200 and isinstance(execute_payload, dict) else None
        final_status = "execute_error"
        retry_attempted = False
        cancelled = False
        execute_error = None

        if execute_status != 200:
            execute_error = execute_payload

        if task_id:
            if i % 10 == 0:
                cancel_code, _ = request_json("POST", f"/{task_id}/cancel", timeout=30)
                cancelled = cancel_code == 200

            deadline = time.time() + 180
            while time.time() < deadline:
                status_code, status_payload = request_json("GET", f"/{task_id}/status", timeout=30)
                if status_code != 200:
                    time.sleep(0.5)
                    continue
                terminal = status_payload.get("status")
                if terminal in {"completed", "failed", "cancelled"}:
                    final_status = terminal
                    break
                time.sleep(0.5)

            if i % 15 == 0 and final_status == "failed":
                retry_code, _ = request_json("POST", f"/{task_id}/retry", timeout=60)
                retry_attempted = retry_code == 200
                if retry_attempted:
                    deadline = time.time() + 180
                    while time.time() < deadline:
                        status_code, status_payload = request_json("GET", f"/{task_id}/status", timeout=30)
                        if status_code == 200 and status_payload.get("status") in {"completed", "failed", "cancelled"}:
                            final_status = status_payload.get("status")
                            break
                        time.sleep(0.5)

        rounds.append(
            {
                "round": i,
                "session_id": session_id,
                "task_id": task_id,
                "execute_status": execute_status,
                "execute_error": execute_error,
                "final_status": final_status,
                "cancelled": cancelled,
                "retry_attempted": retry_attempted,
                "elapsed_seconds": round(time.time() - round_start, 3),
            }
        )

    summary = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "total_rounds": len(rounds),
        "completed": sum(1 for item in rounds if item["final_status"] == "completed"),
        "failed": sum(1 for item in rounds if item["final_status"] == "failed"),
        "cancelled": sum(1 for item in rounds if item["final_status"] == "cancelled"),
        "other": sum(1 for item in rounds if item["final_status"] not in {"completed", "failed", "cancelled"}),
        "avg_round_seconds": round(sum(item["elapsed_seconds"] for item in rounds) / len(rounds), 3),
        "total_elapsed_seconds": round(time.time() - all_start, 3),
    }
    return summary, rounds


def main() -> None:
    summary, rounds = run()
    output = {
        "summary": summary,
        "rounds": rounds,
    }

    output_path = Path(__file__).with_name("t055-real-e2e-30r-20260329.json")
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False))
    print(str(output_path))


if __name__ == "__main__":
    main()
