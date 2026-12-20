"""Candidate labels and categories: a missing source and a fenced one read the same to an assistant."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from collator import CollatorError, package_tables, packages, sources, workspace
from collator.cli import main as cli_main
from collator.workspace import WorkspaceError
from collator_finance import candidate_categories, candidate_labels
from _addon import PROFILES, ROOT, TempCache, assistant, person


class CandidateRefusalTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(TempCache())
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))

    def write(self, relpath, content):
        path = self.root / "inputs" / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def register(self, ws, relpath, content, **kwargs):
        taken = sources.add_paths(ws, [self.write(relpath, content)], **kwargs)
        return (taken.added + taken.already)[0]["id"]

    def setup_accounting(self, name, profile, rows):
        ws = workspace.init(self.root / f"{name}-{profile}", profile)
        packages.install(ws, ROOT / "packages/accounting")
        book = self.root / f"{name}-{profile}-book.csv"
        with book.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["id", "date", "account", "currency", "amount", "affidavit_line", "source", "locator"])
            writer.writerows(rows)
        package_tables.import_table(ws, "accounting", "transactions", book, table="book", why="invented working ledger")
        return ws

    def test_fin36_candidate_labels_and_categories_unify_missing_and_fenced_assistant_refusals(self):
        missing_sid = "src-000000000000"

        for profile in PROFILES:
            with self.subTest(profile=profile):
                ws = self.setup_accounting("ledger36", profile, [
                    ["A", "2090-04-02", "Sample", "USD", "-10.00", "Supplies", "open.txt", "l1"],
                ])
                packages.install(ws, ROOT / "packages/statement-ledger")
                tax = self.write(f"ledger36-{profile}/tax.csv", "main,sub\nSupplies,Paper\n")
                package_tables.import_table(ws, "statement-ledger", "category_taxonomy", tax,
                                            table="tax", why="invented taxonomy")

                strict_fence = "privileged" if profile == "court-matter" else "restricted"
                ai_fence = "minor" if profile == "court-matter" else "identifying"
                open_sid = self.register(ws, f"ledger36-{profile}/open.txt", "Open invented description\n")
                strict_sid = self.register(ws, f"ledger36-{profile}/strict.txt", "STRICT-CANARY\n", fences=[strict_fence])
                ai_sid = self.register(ws, f"ledger36-{profile}/ai.txt", "AI-CANARY\n", fences=[ai_fence])
                book_sid = package_tables._bindings(ws, "accounting", "transactions")["book"]["source"]

                def fail_transport(*args, **kwargs):
                    raise AssertionError("Refused candidate request reached model transport")

                label_requests = [
                    {"items": [{"item": "probe-missing", "original_description": "Invented", "working_description": None,
                                "provenance": [{"source": missing_sid, "origin": missing_sid + "#l1"}]}]},
                    {"items": [{"item": "probe-strict", "original_description": "STRICT-CANARY", "working_description": None,
                                "provenance": [{"source": strict_sid, "origin": strict_sid + "#l1"}]}]},
                    {"items": [{"item": "probe-ai", "original_description": "AI-CANARY", "working_description": None,
                                "provenance": [{"source": ai_sid, "origin": ai_sid + "#l1"}]}]},
                    {"items": [{"item": "probe-table", "original_description": "Invented", "working_description": None,
                                "provenance": [{"source": book_sid, "origin": book_sid + "#row:1"}]}]},
                    {"items": [{"item": "probe-missing-rec", "original_description": "Invented", "working_description": None,
                                "provenance": [{"source": open_sid, "record": "rec-000000000000"}]}]},
                    {"items": [{"item": "probe-missing-tbl", "original_description": "Invented", "working_description": None,
                                "provenance": [{"source": open_sid, "table": "no_such_table"}]}]},
                ]
                category_requests = [
                    {"items": [{"item": "probe-missing", "description": "Invented",
                                "provenance": [{"source": missing_sid, "origin": missing_sid + "#l1"}]}]},
                    {"items": [{"item": "probe-strict", "description": "STRICT-CANARY",
                                "provenance": [{"source": strict_sid, "origin": strict_sid + "#l1"}]}]},
                    {"items": [{"item": "probe-ai", "description": "AI-CANARY",
                                "provenance": [{"source": ai_sid, "origin": ai_sid + "#l1"}]}]},
                    {"items": [{"item": "probe-table", "description": "Invented",
                                "provenance": [{"source": book_sid, "origin": book_sid + "#row:1"}]}]},
                ]

                with assistant():
                    label_results = []
                    for req in label_requests:
                        with self.assertRaises(CollatorError) as caught:
                            candidate_labels.propose(ws, req, model="invented-model", transport=fail_transport)
                        exc = caught.exception
                        self.assertIs(type(exc), CollatorError)
                        msg = str(exc)
                        self.assertEqual(msg, candidate_labels.ASSISTANT_REFUSAL)
                        self.assertIn("fenced from local models", msg)
                        for secret in (missing_sid, strict_sid, ai_sid, book_sid, strict_fence, ai_fence,
                                       "STRICT-CANARY", "AI-CANARY"):
                            self.assertNotIn(secret, msg)
                        label_results.append((type(exc), msg))
                    self.assertEqual(len(set(label_results)), 1, label_results)

                    cat_results = []
                    for req in category_requests:
                        with self.assertRaises(CollatorError) as caught:
                            candidate_categories.propose(ws, req, model="invented-model", transport=fail_transport)
                        exc = caught.exception
                        self.assertIs(type(exc), CollatorError)
                        msg = str(exc)
                        self.assertEqual(msg, candidate_labels.ASSISTANT_REFUSAL)
                        for secret in (missing_sid, strict_sid, ai_sid, book_sid, strict_fence, ai_fence,
                                       "STRICT-CANARY", "AI-CANARY"):
                            self.assertNotIn(secret, msg)
                        cat_results.append((type(exc), msg))
                    self.assertEqual(len(set(cat_results)), 1, cat_results)

                    # CLI also produces identical exit code and output for missing vs AI-fenced sources.
                    for subcmd, req_pair in (
                        ("labels", (label_requests[0], label_requests[1])),
                        ("categories", (category_requests[0], category_requests[1])),
                    ):
                        cli_outputs = []
                        for req in req_pair:
                            buf = io.StringIO()
                            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                                code = cli_main(["candidate", subcmd, json.dumps(req), "--model", "invented-model",
                                                 "--json", "-w", str(ws.root)])
                            self.assertNotEqual(code, 0)
                            cli_outputs.append((code, buf.getvalue()))
                        self.assertEqual(cli_outputs[0], cli_outputs[1], subcmd)

                # Person mode keeps distinct WorkspaceError for nonexistent sources vs FENCED_ERROR for fenced sources.
                with person():
                    with self.assertRaises(WorkspaceError) as missing_lbl:
                        candidate_labels.propose(ws, label_requests[0], model="invented-model", transport=fail_transport)
                    self.assertIn(missing_sid, str(missing_lbl.exception))

                    with self.assertRaises(CollatorError) as missing_cat:
                        candidate_categories.propose(ws, category_requests[0], model="invented-model", transport=fail_transport)
                    self.assertEqual(str(missing_cat.exception), candidate_labels.FENCED_ERROR)

                    with self.assertRaises(CollatorError) as fenced_lbl:
                        candidate_labels.propose(ws, label_requests[1], model="invented-model", transport=fail_transport)
                    self.assertIs(type(fenced_lbl.exception), CollatorError)
                    self.assertEqual(str(fenced_lbl.exception), candidate_labels.FENCED_ERROR)


if __name__ == "__main__":
    unittest.main()
