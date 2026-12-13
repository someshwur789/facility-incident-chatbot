"""Run against a THROWAWAY database: TEST_DATABASE_URL=... python -m unittest discover tests"""
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import agent, db, tools
from core.ml import classify

URL = os.getenv("TEST_DATABASE_URL")


class FakeMessage(NS):
    def model_dump(self, **_):
        return {"role": "assistant", "tool_calls": [
            {"id": c.id, "type": "function",
             "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in self.tool_calls]}


class FakeClient:
    """Stands in for the LLM: replays scripted responses."""
    def __init__(self, *steps):
        self.steps = list(steps)
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **_):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, str):
            message = FakeMessage(content=step, tool_calls=None)
        else:
            name, args = step
            call = NS(id="c1", function=NS(name=name, arguments=json.dumps(args)))
            message = FakeMessage(content=None, tool_calls=[call])
        return NS(choices=[NS(message=message)])


class ClassifierTests(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(classify("the tap is leaking")["category"], "Plumbing")
        self.assertEqual(classify("lift is out of order")["category"], "Elevator")

    def test_safety_override(self):
        self.assertEqual(classify("sparks from the distribution board")["priority"], "Critical")
        self.assertFalse(classify("fire extinguisher has expired")["safety_override"])


@unittest.skipUnless(URL, "set TEST_DATABASE_URL")
class AppTests(unittest.TestCase):
    def setUp(self):
        db.init_db(URL)
        db.Base.metadata.drop_all(db.init_db())
        db.Base.metadata.create_all(db.init_db())

    def test_create_get_update_search(self):
        made = tools.create_incident("the tap is leaking", "3rd floor pantry", reported_by="asha")["created"]
        self.assertEqual(made["team"], "Plumbing Services")
        tools.update_incident("inc-1", status="resolved", note="washer replaced", changed_by="ravi")
        got = tools.get_incident("INC-0001")["incident"]
        self.assertEqual(got["status"], "Resolved")
        self.assertEqual(len(got["history"]), 2)
        self.assertEqual(tools.search_incidents(query="TAP")["count"], 1)
        self.assertEqual(tools.search_incidents(query="%")["count"], 0)

    def test_validation_and_duplicates(self):
        self.assertIn("error", tools.create_incident("the tap is leaking", "unknown"))
        tools.create_incident("the tap is leaking", "Pantry")
        self.assertIn("possible_duplicate", tools.create_incident("tap is leaking again", "pantry"))
        self.assertIn("error", tools.execute("update_incident", {"incident_id": "1", "status": "Done"}))
        self.assertIn("error", tools.execute("get_incident", {"incident_id": "abc"}))

    def test_correction_becomes_training_data(self):
        tools.create_incident("the tap is leaking", "Pantry")
        self.assertEqual(db.verified_examples(), [])
        tools.update_incident(1, priority="High")
        self.assertEqual(db.verified_examples()[0]["priority"], "High")

    def test_offline_conversation(self):
        state = {}
        self.assertIn("Where", agent.offline_reply("my chair is broken and wobbly", state))
        self.assertIn("INC-0001", agent.offline_reply("cabin 4", state))
        self.assertIn("INC-0001", agent.offline_reply("show open incidents", state))
        self.assertIn("In Progress", agent.offline_reply("mark INC-1 in progress", state))
        self.assertIn("Low", agent.offline_reply("set priority of INC-1 to low", state))
        self.assertIn("call", agent.offline_reply("I can see smoke coming out in the server room", state))

    def test_llm_tool_loop(self):
        client = FakeClient(("create_incident", {"description": "gas leak suspected", "location": "canteen",
                                                 "priority": "Low", "reported_by": "spoof"}), "Logged.")
        text, used = agent.llm_reply([{"role": "user", "content": "gas leak in canteen"}], "asha", client, "fake")
        self.assertEqual(used, ["create_incident"])
        self.assertIn("emergency", text)
        row = db.get(1)
        self.assertEqual((row["priority"], row["reported_by"]), ("Critical", "asha"))

    def test_llm_failure_after_tool_does_not_repeat(self):
        client = FakeClient(("create_incident", {"description": "the tap is leaking", "location": "lab 2"}),
                            RuntimeError("network"))
        text, _ = agent.llm_reply([{"role": "user", "content": "x"}], client=client, model="fake")
        self.assertIn("INC-0001", text)
        self.assertEqual(len(db.search()), 1)


if __name__ == "__main__":
    unittest.main()
