"""What an assistant is shown of fenced material by this add-on's commands, under both profiles."""
import json
import tempfile
import unittest
from pathlib import Path

from collator import addons
from collator import records as R
from collator import workspace as W
from collator_finance import candidate_categories
from _addon import PROFILES, ROOT
from test_assistant_boundary import SEARCH_FENCE, TRUE_QUOTE, Boundary  # Collator's own, with its invented workspaces


class FinanceBoundaryTests(Boundary):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        addons.add(ROOT)

    def test_financial_schedule_withholds_fenced_rows_and_citations(self):
        for profile in PROFILES:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                ws = W.init(Path(tmp) / "workspace", profile)
                fx = {"ws": ws, "w": ["-w", str(ws.root)]}
                for package in ("accounting", "financial-chronology"):
                    code, out = self.person(fx, "package", "install", str(ROOT / "packages" / package), "--why", "invented schedule")
                    self.assertEqual(code, 0, out)
                items = Path(tmp) / "items.csv"
                balances = Path(tmp) / "balances.csv"
                items.write_text("id,item,kind,title,owner,note\nI1,open,asset,Open equipment,Aster,\n"
                                 "I2,closed,asset,Zinnia schedule,Aster,\n", encoding="utf-8")
                balances.write_text("id,date,account,currency,balance,kind,owner,institution,description\n"
                                    "B1,2090-06-30,open,USD,1.00,asset,Aster,Invented bank,open\n"
                                    "B2,2090-06-30,closed,USD,9.00,asset,Aster,Invented bank,zinnia amount\n", encoding="utf-8")
                for package, dataset, path, table in (
                    ("financial-chronology", "items", items, "schedule_items"),
                    ("accounting", "balances", balances, "schedule_balances"),
                ):
                    code, out = self.person(fx, "package", "import", package, dataset, str(path),
                                            "--table", table, "--why", "invented schedule")
                    self.assertEqual(code, 0, out)
                W.set_fence_policy(ws.root, "financial", [])
                for row in ("schedule_items/I2", "schedule_balances/B2"):
                    R.set_fences(ws, row, [SEARCH_FENCE[profile]], why="close the invented row")
                request = json.dumps({"as_of": "2090-06-30", "currency": "USD",
                                      "selected": {"values": [], "classifications": [], "milestones": []}})
                code, out = self.person(fx, "financial-schedule", request, "--json")
                self.assertEqual(code, 0, out)
                self.assertIn("Zinnia schedule", out)
                code, out = self.assistant(fx, "financial-schedule", request, "--json")
                self.assertEqual(code, 0, out)
                self.assertIn("Open equipment", out)
                self.assertWithheld(out, what="financial schedule")
                self.assertNotIn("schedule_items/I2", out)
                self.assertNotIn("schedule_balances/B2", out)
                self.assertGreater(json.loads(out)["evidence_appendix"]["withheld"], 0)

    def test_statement_reads_are_person_only(self):
        for profile in PROFILES:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                ws = W.init(Path(tmp) / "workspace", profile)
                fx = {"ws": ws, "w": ["-w", str(ws.root)]}
                for package in ("accounting", "statement-ledger"):
                    code, out = self.person(fx, "package", "install", str(ROOT / "packages" / package), "--why", "invented register")
                    self.assertEqual(code, 0, out)
                entities = Path(tmp) / "entities.csv"
                entities.write_text("entity,name,kind\naster,Zinnia holder,person\n", encoding="utf-8")
                code, out = self.person(fx, "package", "import", "statement-ledger", "entities", str(entities),
                                        "--table", "register_entities", "--why", "invented register")
                self.assertEqual(code, 0, out)
                request = json.dumps({"since": "2090-01-01", "until": "2090-12-31"})
                before = ws.records_log.read_bytes()
                for command in ("statement-register", "statement-ledger", "daily-balances", "activity-report"):
                    with self.subTest(command=command):
                        code, out = self.person(fx, command, request, "--json")
                        self.assertEqual(code, 0, out)
                        if command not in ("daily-balances", "activity-report"):
                            self.assertIn("Zinnia holder", out)
                        code, out = self.assistant(fx, command, request, "--json")
                        self.assertNotEqual(code, 0, out)
                        self.assertIn("Only the person", out)
                        self.assertWithheld(out, what=command)
                for command in ("household-cashflow", "expert-reconciliation"):
                    code, out = self.assistant(fx, command, request, "--json")
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("Only the person", out)
                    self.assertWithheld(out, what=command)
                self.assertEqual(ws.records_log.read_bytes(), before)

    def test_transaction_category_candidates_refuse_fenced_descriptions_before_a_model(self):
        def check(fx):
            for package in ("accounting", "statement-ledger"):
                code, out = self.person(fx, "package", "install", str(ROOT / "packages" / package), "--why", "invented categories")
                self.assertEqual(code, 0, out)
            taxonomy = fx["files"] / "taxonomy.csv"
            taxonomy.write_text("main,sub\nFood,Groceries\n", encoding="utf-8")
            code, out = self.person(fx, "package", "import", "statement-ledger", "category_taxonomy", str(taxonomy),
                                    "--table", "category_taxonomy", "--why", "invented categories")
            self.assertEqual(code, 0, out)
            request = {"items": [{
                "item": "invented-flow", "description": TRUE_QUOTE,
                "provenance": [{"source": fx["kid"], "origin": fx["kid"] + "#l1"}],
            }]}
            with self.assertRaisesRegex(Exception, "fenced from local models"):
                candidate_categories.propose(
                    fx["ws"], request, model="invented-never-called",
                    transport=lambda *_: self.fail("a fenced description reached a model"),
                )
        self.both(check)

    def test_workbook_sync_is_person_only(self):
        def check(fx):
            request = json.dumps({"workbook": "invented.xlsx", "manifest": "invented.json"})
            code, out = self.assistant(fx, "workbook-sync", request)
            self.assertNotEqual(code, 0)
            self.assertIn("Only the person", out)
            self.assertWithheld(out, what="workbook sync")
        self.both(check)

    def test_display_label_candidates_refuse_fenced_descriptions_before_a_model(self):
        def check(fx):
            request = json.dumps({"items": [{
                "item": "invented-flow", "original_description": "The zinnia teacher called home.",
                "working_description": None,
                "provenance": [{"source": fx["kid"], "origin": fx["kid"] + "#l2"}],
            }]})
            code, out = self.assistant(fx, "candidate", "labels", request, "--model", "invented-never-called", "--json")
            self.assertNotEqual(code, 0)
            self.assertIn("fenced from local models", out)
            self.assertWithheld(out, what="display-label candidate refusal")
            self.assertNotIn(fx["kid"], out)
        self.both(check)


if __name__ == "__main__":
    unittest.main()
