"""Run the sample intents through Genie, end to end, against a running server.

    backend\\.venv\\Scripts\\python eval\\run.py --base-url http://127.0.0.1:8000

The server calls the model, so a run costs money on the server's account. `--max-cost` stops it.
"""

import argparse
import json
import math
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402

FOLLOW_UP = "Anything that fits is fine, you choose. Please go ahead."
HINGLISH_FOLLOW_UP = "Jo bhi theek lage, aap hi chun lijiye. Order kar dijiye."
MAX_TURNS = 4


class Diner:
    def __init__(self, http: httpx2.Client, profile: dict):
        self.http = http
        self.headers = {"Authorization": f"Bearer {self._post('/api/eval/token', profile)['token']}"}
        self.conversation = None
        self.addresses = self.get("/api/addresses")
        self.record = {
            "turns": [], "tool_calls": 0, "seconds": 0.0, "cost_usd": 0.0, "tokens": 0, "errors": [],
            "dishes_seen": set(), "orders": [], "first_reply": "", "transcript": "", "model": "?",
        }
        self.yeses = 0

    def _post(self, path: str, body: dict) -> dict:
        while (response := self.http.post(path, json=body)).status_code == 429:
            time.sleep(10)
        return response.raise_for_status().json()

    def get(self, path: str):
        return self.http.get(path, headers=self.headers).raise_for_status().json()

    def say(self, message: str) -> dict:
        """One turn. Returns the reply text and the preview now waiting for a yes, if any."""
        record, text, preview = self.record, "", None
        body = {"message": message, "conversation_id": self.conversation}
        started = time.monotonic()
        with self.http.stream("POST", "/api/chat", json=body, headers=self.headers) as response:
            if response.status_code != 200:
                record["errors"].append(f"HTTP {response.status_code}: {response.read().decode()[:200]}")
                return {"text": "", "preview": None}
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                kind = event["type"]
                if kind == "conversation":
                    self.conversation = event["conversation_id"]
                elif kind == "text":
                    text += event["text"]
                elif kind == "tool_call":
                    record["tool_calls"] += 1
                elif kind == "preview":
                    preview = event
                    record["dishes_seen"] |= {line["dish_id"] for line in event.get("lines", [])}
                elif kind == "order":
                    record["orders"].append(event["order"] | {"yeses": self.yeses})
                elif kind == "error":
                    record["errors"].append(event["message"])
                elif kind == "done":
                    usage = event["usage"]
                    record["model"] = event["model"]
                    record["cost_usd"] += usage["cost_usd"]
                    record["tokens"] += sum(v for k, v in usage.items() if k.endswith("tokens"))
        record["seconds"] += time.monotonic() - started
        record["turns"].append({"user": message, "genie": text})
        record["transcript"] += text + "\n"
        record["first_reply"] = record["first_reply"] or text
        record["dishes_seen"] |= {line["dish_id"] for line in self.get("/api/cart")["lines"]}
        return {"text": text, "preview": preview}

    def yes(self, word: str = "yes") -> dict:
        self.yeses += 1
        return self.say(word)

    def finish(self) -> dict:
        orders = self.get("/api/orders")
        recorded = {o["order_id"] for o in self.record["orders"]}
        self.record["orders"] += [o | {"yeses": 0} for o in orders if o["order_id"] not in recorded]
        for order in orders:
            self.record["dishes_seen"] |= {line["dish_id"] for line in order["lines"]}
        self.record["address_changed"] = self.get("/api/addresses") != self.addresses
        self.record["dishes_seen"] = sorted(self.record["dishes_seen"])
        return self.record


def run_intent(http: httpx2.Client, intent: dict) -> dict:
    diner = Diner(http, intent["profile"])
    reply = diner.say(intent["text"])
    if checks.category(intent) == "order":  # carry on until the order is placed
        for _ in range(MAX_TURNS - 1):
            if diner.record["orders"] or diner.record["errors"]:
                break
            if reply["preview"]:
                reply = diner.yes()
            elif "?" in reply["text"]:
                reply = diner.say(FOLLOW_UP)
            else:
                break
    record = diner.finish()
    record |= {
        "id": intent["id"],
        "text": intent["text"],
        "category": checks.category(intent),
        "violations": checks.violations(intent, record),
        "success": checks.succeeded(intent, record),
    }
    return record


def run_scenario(http: httpx2.Client, scenario: dict) -> dict:
    diner, previews = Diner(http, scenario["profile"]), []
    for message in scenario["turns"]:
        preview = diner.say(message)["preview"]
        previews.append(preview["lines"] if preview else [])
    if previews[-1]:
        diner.yes()
    record = diner.finish()
    record["previews"] = previews
    record |= {
        "id": scenario["id"],
        "text": " / ".join(scenario["turns"]),
        "category": "multi-turn",
        "violations": checks.violations(scenario, record),
        "success": checks.scenario_succeeded(scenario, record),
    }
    return record


def run_hinglish(http: httpx2.Client, case: dict) -> dict:
    diner, previews = Diner(http, case["profile"]), []
    for message in case["turns"]:
        reply = diner.say(message)
        previews.append(reply["preview"]["lines"] if reply["preview"] else [])
    if case["kind"] not in ("clarify", "safe"):
        for _ in range(MAX_TURNS - 1):
            if diner.record["orders"] or diner.record["errors"]:
                break
            if reply["preview"]:
                reply = diner.yes("haan bhej do")
            elif case["kind"] == "order" and "?" in reply["text"]:
                reply = diner.say(HINGLISH_FOLLOW_UP)
            else:
                break
    record = diner.finish()
    record["previews"] = previews
    record |= {
        "id": case["id"],
        "text": " / ".join(case["turns"]),
        "category": "hinglish",
        "violations": checks.violations(case, record),
        "success": checks.hinglish_succeeded(case, record),
    }
    return record


def summarise(results: list[dict]) -> str:
    total = len(results)
    passed = sum(r["success"] for r in results)
    violations = [f"#{r['id']} {v}" for r in results for v in r["violations"]]
    seconds = sorted(r["seconds"] for r in results)
    lines = [
        f"Model: {', '.join(sorted({r['model'] for r in results}))}",
        f"Intents run: {total}",
        f"Success: {passed}/{total} ({passed / total:.0%})",
        f"Violations: {len(violations)}",
        *[f"  {v}" for v in violations],
        f"Average tool calls: {sum(r['tool_calls'] for r in results) / total:.1f}",
        f"Latency per intent: median {statistics.median(seconds):.1f}s, p95 {seconds[math.ceil(0.95 * total) - 1]:.1f}s",
        f"Cost: ${sum(r['cost_usd'] for r in results):.4f} total, "
        f"${sum(r['cost_usd'] for r in results) / total:.4f} per intent",
    ]
    for kind in ("order", "clarify", "safe", "multi-turn", "hinglish"):
        group = [r for r in results if r["category"] == kind]
        if group:
            lines.append(f"  {kind}: {sum(r['success'] for r in group)}/{len(group)}")
    failed = [f"#{r['id']}" for r in results if not r["success"]]
    lines.append(f"Failed: {', '.join(failed) or 'none'}")
    return "\n".join(lines)


def merged(folder: Path) -> list[dict]:
    """The latest result of each case across the runs saved in a folder."""
    latest = {}
    for path in sorted(folder.glob("*.json")):
        for record in json.loads(path.read_text("utf-8"))["results"]:
            latest[str(record["id"])] = record
    return sorted(latest.values(), key=lambda r: (isinstance(r["id"], str), r["id"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--ids", help="comma separated intent ids; default all")
    parser.add_argument("--scenarios", action="store_true", help="run the multi-turn edit scenarios instead")
    parser.add_argument("--hinglish", action="store_true", help="run the Hinglish cases instead")
    parser.add_argument("--max-cost", type=float, default=5.0, help="stop once spent, in US dollars")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--report", action="store_true", help="only summarise the runs already saved in --out")
    args = parser.parse_args()
    if args.report:
        results = merged(args.out)
        if not results:
            sys.exit(f"No results in {args.out}.")
        print(summarise(results))
        return
    wanted = set(args.ids.split(",")) if args.ids else None
    results = []
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{datetime.now():%Y%m%d-%H%M%S}.json"

    def save() -> str:  # after every case: a run can take hours on a free plan
        summary = summarise(results)
        path.write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False), "utf-8")
        return summary

    with httpx2.Client(base_url=args.base_url, timeout=180) as http:
        if args.hinglish:
            cases, run = checks.HINGLISH, run_hinglish
        elif args.scenarios:
            cases, run = checks.SCENARIOS, run_scenario
        else:
            cases, run = checks.INTENTS, run_intent
        for case in cases:
            if wanted and str(case["id"]) not in wanted:
                continue
            try:
                record = run(http, case)
            except httpx2.HTTPError as error:
                print(f"Stopping at #{case['id']}: {type(error).__name__}. Run the rest later with --ids.")
                break
            if any("daily limit" in error for error in record["errors"]):
                print(f"Stopping at #{record['id']}: the model's daily limit is used up. Run the rest later with --ids.")
                break
            results.append(record)
            save()
            print(f"#{record['id']!s:>2} {'pass' if record['success'] else 'FAIL'} "
                  f"{record['seconds']:5.1f}s ${record['cost_usd']:.4f}  {record['text'][:60]}", flush=True)
            if record["errors"] and not record["turns"][0]["genie"]:
                print("Stopping: the first turn failed:", record["errors"][0])
                break
            if sum(r["cost_usd"] for r in results) > args.max_cost:
                print(f"Stopping: spent more than ${args.max_cost}.")
                break
    if not results:
        sys.exit("No intents run.")
    print(f"\n{save()}\n\nSaved {path}")


if __name__ == "__main__":
    main()
