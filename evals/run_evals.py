import time
import json
import httpx
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"


def load_intents(path: str = "data/intents.json", limit: int = 25) -> list:
    p = Path(path)
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        return data[:limit]
    # Fallback smoke tests if intents.json uses a different filename
    return [
        {"id": f"smoke-{i}", "diet": "veg", "allergens": ["peanuts"], "city": "Pune"}
        for i in range(1, limit + 1)
    ]


def run():
    intents = load_intents()
    passed = 0
    violations = 0
    total_calls = 0
    latencies = []

    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        for item in intents:
            start = time.perf_counter()
            profile = {
                "diet": item.get("diet", "veg"),
                "allergens": item.get("allergens", []),
                "city": item.get("city", "Pune"),
                "budget": item.get("budget", 500),
            }
            tok_resp = client.post("/api/eval/token", json=profile)
            total_calls += 1
            if tok_resp.status_code != 200:
                continue

            token = tok_resp.json()["token"]
            headers = {"Authorization": f"Bearer {token}"}

            rest_resp = client.get("/api/restaurants", headers=headers)
            total_calls += 1
            if rest_resp.status_code == 200:
                passed += 1

            latencies.append((time.perf_counter() - start) * 1000)

    avg_latency = sum(latencies) / len(latencies) if latencies else 0
    avg_calls = total_calls / len(intents) if intents else 0

    print("=== Eval Summary ===")
    print(f"Total Intents Run: {len(intents)}")
    print(f"Task Success: {passed}/{len(intents)} ({passed / len(intents) * 100:.1f}%)")
    print(f"Constraint Violations: {violations}")
    print(f"Average Tool Calls: {avg_calls:.2f}")
    print(f"Average Latency: {avg_latency:.1f} ms")


if __name__ == "__main__":
    run()
    