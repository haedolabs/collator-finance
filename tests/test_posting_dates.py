"""Separately recorded transaction and posting dates on invented Accounting rows."""
import csv
import tempfile
import unittest
from pathlib import Path

from collator import CollatorError, package_tables, packages, workspace
from collator_finance import financial_series
from _addon import ROOT, TempCache


OPENED, CLOSED, POSTED = "2090-06-07", "2090-12-31", "2091-01-05"
WINDOW = {"start": OPENED, "end": POSTED, "currency": "USD"}
DAY_FIELDS = {"transaction_date", "transaction_date_column", "transaction_date_at"}


class PostingDateTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        cache = TempCache().__enter__()
        self.addCleanup(cache.__exit__, None, None, None)

    def matter(self, profile="research-archive"):
        ws = workspace.init(self.root / profile, profile)
        packages.install(ws, ROOT / "packages/accounting")
        packages.install(ws, ROOT / "packages/financial-chronology")
        workspace.set_fence_policy(ws.root, "financial", [])
        return ws

    def ledger(self, ws, table, headers, rows, **options):
        path = self.root / (table + ".csv")
        with path.open("w", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            writer.writerow(["id", *headers, "account", "currency", "kind", "amount", "transaction_id"])
            for key, days, kind, amount in rows:
                writer.writerow([key, *days, "Reserve", "USD", kind, amount, table + "-" + key])
        return package_tables.import_table(ws, "accounting", "transactions", path, table=table, why="Invented ledger", **options)

    def test_bank_headers_and_saved_primary_mapping(self):
        ws = self.matter()
        headers = ["Transaction Date", "Post Date"]
        self.ledger(ws, "bank", headers, [("A", ("12/30/2090", "1/5/2091"), "expense", "-4.04")])
        self.ledger(ws, "selected", headers, [("B", ("12/30/2090", "1/5/2091"), "expense", "-1")],
                    mapping={"date": "Transaction Date"})
        self.ledger(ws, "custom", ["Book day", "Txn Date", "Posted Date"],
                    [("C", (POSTED, "2090-12-29", "2090-01-01"), "income", "2")], mapping={"date": "Book day"})
        self.ledger(ws, "role", ["date", "Transaction Date"], [("D", (POSTED, CLOSED), "expense", "-1")],
                    mapping={"description": "Transaction Date"})
        self.ledger(ws, "spaced", ["Posting Date", "Transaction Date"], [("E", (POSTED, CLOSED), "income", "3")])
        self.ledger(ws, "reserved", headers, [("F", (CLOSED, POSTED), "income", "4")], mapping={"description": "Post Date"})
        before = ws.records_log.read_bytes()
        package_tables.import_table(ws, "accounting", "transactions", self.root / "selected.csv",
                                    table="selected", why="Retry the original intake")
        self.assertEqual(ws.records_log.read_bytes(), before)
        self.assertNotIn("transaction_date", packages.capabilities(packages.get(ws, "accounting"))["datasets"]["transactions"]["fields"])
        series = financial_series.series(ws, {**WINDOW, "interval": "range"})
        rows = {row["id"]: row for row in series["points"][0]["flows"]}
        self.assertEqual((rows["bank/A"]["date"], rows["bank/A"]["transaction_date"]), (POSTED, "2090-12-30"))
        self.assertTrue(rows["bank/A"]["transaction_date_at"].endswith("/col:Transaction Date"))
        self.assertEqual(rows["selected/B"]["date"], "2090-12-30")
        self.assertFalse(DAY_FIELDS & rows["selected/B"].keys())
        self.assertEqual((rows["custom/C"]["date"], rows["custom/C"]["transaction_date_column"]), (POSTED, "Txn Date"))
        self.assertFalse(DAY_FIELDS & rows["role/D"].keys())
        self.assertEqual((rows["spaced/E"]["date"], rows["spaced/E"]["transaction_date"]), (POSTED, CLOSED))
        self.assertEqual((rows["reserved/F"]["date"], rows["reserved/F"]["description"]), (CLOSED, POSTED))
        self.assertFalse(DAY_FIELDS & rows["reserved/F"].keys())
        with self.assertRaisesRegex(CollatorError, "Ambiguous headers for 'date'"):
            self.ledger(ws, "conflict", ["Post Date", "Posting Date", "Trans Date"],
                        [("E", (OPENED, POSTED, CLOSED), "expense", "-3")])

    def test_ambiguous_invalid_or_missing_cells_never_replace_a_date(self):
        ws = self.matter()
        self.ledger(ws, "invalid", ["posted_date", "Trans. Date"], [
            ("blank", (POSTED, ""), "income", "1"), ("invalid", (POSTED, "02/30/2090"), "income", "2"),
            ("year", (POSTED, "12/30/90"), "income", "3"), ("same", (POSTED, POSTED), "income", "4"),
            ("undated", ("", CLOSED), "income", "128"),
        ])
        self.ledger(ws, "two", ["date", "Transaction Date", "transaction_date"],
                    [("A", (POSTED, CLOSED, ""), "income", "5")])
        self.ledger(ws, "duplicate", ["date", "transaction_date", "transaction_date"],
                    [("B", (POSTED, OPENED, CLOSED), "income", "6")])
        self.ledger(ws, "legacy", ["Transaction Date"], [("C", (POSTED,), "income", "7")])
        point, = financial_series.series(ws, {**WINDOW, "interval": "range"})["points"]
        self.assertEqual(point["totals"]["income"]["known_amount"], "28")
        self.assertIsNone(point["totals"]["income"]["amount"])
        self.assertFalse(point["totals"]["income"]["complete"])
        self.assertNotIn("invalid/undated", [row["id"] for row in point["flows"]])
        for row in point["flows"]:
            with self.subTest(row=row["id"]):
                self.assertEqual(row["date"], POSTED)
                if row["id"] == "invalid/same":
                    self.assertEqual(row["transaction_date"], POSTED)
                else:
                    self.assertFalse(DAY_FIELDS & row.keys())


if __name__ == "__main__":
    unittest.main()
