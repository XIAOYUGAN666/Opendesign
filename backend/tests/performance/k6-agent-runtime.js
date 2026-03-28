import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    execute_status_retry: {
      executor: "ramping-vus",
      startVUs: 1,
      stages: [
        { duration: "30s", target: 10 },
        { duration: "60s", target: 30 },
        { duration: "30s", target: 0 },
      ],
      gracefulRampDown: "30s",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<1000"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const API_KEY = __ENV.AGENT_API_KEY || "dev-local-key";
const TENANT_ID = __ENV.TENANT_ID || "opendesign-prod";
const CLIENT_ID = __ENV.CLIENT_ID || "web-console";

function headers() {
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${API_KEY}`,
    "X-Tenant-Id": TENANT_ID,
    "X-Client-Id": CLIENT_ID,
  };
}

export default function () {
  const executePayload = JSON.stringify({
    input_prompt: `k6-load-${__VU}-${__ITER}`,
    model_profile: "unknown:model",
  });

  const executeRes = http.post(`${BASE_URL}/api/agent/execute`, executePayload, {
    headers: headers(),
    timeout: "60s",
  });

  const executeOk = check(executeRes, {
    "execute status is 200": (r) => r.status === 200,
    "execute has task_id": (r) => {
      try {
        return !!JSON.parse(r.body).task_id;
      } catch {
        return false;
      }
    },
  });

  if (!executeOk) {
    sleep(0.5);
    return;
  }

  const taskId = JSON.parse(executeRes.body).task_id;

  const statusRes = http.get(`${BASE_URL}/api/agent/${taskId}/status`, {
    headers: headers(),
    timeout: "60s",
  });
  check(statusRes, {
    "status endpoint returns 200": (r) => r.status === 200,
  });

  const retryRes = http.post(`${BASE_URL}/api/agent/${taskId}/retry`, null, {
    headers: headers(),
    timeout: "60s",
  });
  check(retryRes, {
    "retry returns expected status": (r) => [200, 400, 409].includes(r.status),
  });

  sleep(0.2);
}
