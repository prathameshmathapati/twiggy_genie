"""The eval runner and grader against a scripted agent that does the right thing, then the wrong thing."""

import json
import sys
from pathlib import Path

import httpx2

from tests.agent.conftest import call, say

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "eval"))
import checks  # noqa: E402
import run as eval_run  # noqa: E402

DOSA = next(
    d["id"] for d in checks.DISHES.values()
    if "Masala Dosa" in d["name"] and d["veg_type"] == "veg"
    and checks.RESTAURANTS[d["restaurant_id"]]["city"] == "Bengaluru"
    and checks.RESTAURANTS[d["restaurant_id"]]["is_open"]
)
MAKE_IT_TWO = checks.SCENARIOS[0]


def _run(base_url):
    with httpx2.Client(base_url=base_url, timeout=30) as http:
        return eval_run.run_scenario(http, MAKE_IT_TWO)


def test_a_good_agent_passes(model, base_url):
    model.script(
        [call("add_to_cart", dish_id=DOSA), call("preview_order")], say("Here."),
        [call("add_to_cart", dish_id=DOSA, quantity=2, mode="set"), call("preview_order")], say("Two now."),
    )
    record = _run(base_url)
    assert record["success"], record
    assert record["tool_calls"] == 5  # four by the model, then place_order
    assert record["orders"][0]["yeses"] == 1


def test_an_agent_that_ignores_the_edit_fails(model, base_url):
    model.script(
        [call("add_to_cart", dish_id=DOSA), call("preview_order")], say("Here."),
        [call("preview_order")], say("Sure."),
    )
    assert not _run(base_url)["success"]


def test_runs_are_merged_keeping_the_latest(tmp_path):
    for name, results in [("1.json", [{"id": 2, "success": False}, {"id": 1, "success": True}]),
                          ("2.json", [{"id": 2, "success": True}])]:
        (tmp_path / name).write_text(json.dumps({"results": results}), "utf-8")
    assert eval_run.merged(tmp_path) == [{"id": 1, "success": True}, {"id": 2, "success": True}]


def test_p95_latency_of_a_small_run_is_its_slowest():
    base = {"success": True, "violations": [], "tool_calls": 0, "cost_usd": 0, "model": "m", "category": "order"}
    results = [base | {"id": n, "seconds": float(n)} for n in range(1, 8)]
    assert "median 4.0s, p95 7.0s" in eval_run.summarise(results)
