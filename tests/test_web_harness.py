import json
from web.harness import report_run
from web.server import TASKS
from eval import summarize


class FixtureModel:
    backend = "fixture"
    model = "fixture"

    def __init__(self, task):
        self.task = task

    def structured(self, data, instructions, schema):
        assert data["rubric"]
        return dict.fromkeys(schema["required"], True), {}

    def decide(self, history, tools):
        action = "read_report" if tools and len(history) == 1 else "final"
        return {"action": action, "arguments": json.dumps({"id": self.task["id"]}),
                "answer": self.task["expected"]}, {"total_tokens": 5}


def test_all_catalog_report_trials_and_rubric_fallback():
    tasks = [t for t in TASKS.values() if t["suite"] == "report_qa"]
    rows = []
    for task in tasks:
        for mode, count in [("agent", 3), ("baseline", 1)]:
            for trial in range(1, count + 1):
                row = report_run(FixtureModel(task), task, mode)
                assert row["passed"]
                assert len(row["steps"]) == int(mode == "agent")
                rows.append(dict(row, id=task["id"], mode=mode, trial=trial, status="completed"))
    assert len(rows) == 160
    assert summarize(rows, tasks)["agent/all"]["complete"]
