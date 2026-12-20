"""The packages: the list in their README, and Accounting's reports of invented statements."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from collator import CollatorError, cli, mcp, media, package_reports, packages, records, sources, workspace
from _addon import PROFILES, ROOT, TempCache


class PackageListTests(unittest.TestCase):
    def test_the_package_list_names_every_package_at_its_version(self):
        listed = {}
        for line in (ROOT / "packages" / "README.md").read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if line.startswith("| [") and len(cells) == 4:
                listed[cells[0][1:cells[0].index("]")]] = (cells[1], cells[2], cells[3])
        here = {folder.name: packages.check(folder) for folder in (ROOT / "packages").iterdir() if folder.is_dir()}
        self.assertEqual(sorted(listed), sorted(here))
        for name, manifest in here.items():
            needs = ", ".join(f"{k} {v}" for k, v in sorted((manifest.get("requires") or {}).items())) or "nothing"
            self.assertEqual(listed[name], (manifest["version"], needs, manifest["description"]), name)


class AccountingTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(TempCache())

    def command(self, ws, *args):
        out, err = io.StringIO(), io.StringIO()
        argv = [str(s) for s in args] + ["--json"] + (["-w", str(ws.root)] if ws else [])
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        self.assertEqual(code, 0, err.getvalue() or out.getvalue())
        return json.loads(out.getvalue())

    def csv(self, name, headings, rows):
        p = self.root / name
        with p.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headings)
            writer.writerows(rows)
        return p

    def package_file(self, name, version, requires=None):
        data = {"schema_version": 2, "id": name, "version": version,
                "capabilities": {"visual": {"instructions": "Describe an invented package test item."}}}
        if requires is not None:
            data["requires"] = requires
        path = self.root / ("package-" + name + "-" + version + ".json")
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_financial_rows_affidavit_currency_coverage_and_fences(self):
        path = self.csv("statement.csv", ["id", "Posting Date", "account", "currency", "amount", "credits", "debits",
                                         "payee", "category", "classification", "fa_line", "transaction id"], [
            ["A", "02/01/2026", "Checking", "USD", "", "1250.00", "", "Example employer", "Pay", "income", "Wages", "01"],
            ["B", "02/02/2026", "Checking", "USD", "(40.10)", "", "40.10", "Test market", "Food", "expense", "Groceries", "02"],
            ["C", "2026-02-03", "Checking", "USD", "-50", "", "", "Savings", "", "internal transfer", "", "03"],
            ["D", "2026-02-04", "Checking", "EUR", "-3.25", "", "", "Test market", "Food", "expense", "Groceries", "04"],
            ["E", "2026-02-05", "Checking", "USD", "12,34", "", "", "Test vendor", "", "", "", "05"],
            ["F", "2026-02-06", "Checking", "USD", "5", "", "5", "Test vendor", "", "", "", "06"],
            ["G", "2026-02-08", "Checking", "USD", "-8", "", "", "Repeated reference", "", "", "", "07"],
            ["H", "2026-02-08", "Checking", "USD", "-8", "", "", "Repeated reference", "", "", "", "07"]])
        for profile in PROFILES:
            with self.subTest(profile=profile):
                ws = workspace.init(self.root / profile, profile)
                self.command(ws, "package", "install", ROOT / "packages/accounting")
                with self.assertRaisesRegex(CollatorError, "does not declare visual"):
                    media.add(ws, [path], "sample", package="accounting")
                for _ in range(2):
                    self.command(ws, "package", "import", "accounting", "transactions", path, "--table", "bank_entries",
                                 "--why", "Invented statement")
                result = self.command(ws, "package", "report", "accounting", "transactions", "monthly", "--ledger-only")
                usd = next(g for g in result["groups"] if g["unit"] == "USD")
                self.assertEqual((usd["net"], usd["increases"], usd["decreases"]), ("1159.90", "1250.00", "90.10"))
                self.assertEqual(result["coverage"]["issues"], 4)
                self.assertEqual(len(usd["rows"]), 3)
                affidavit = self.command(ws, "package", "report", "accounting", "transactions", "affidavit", "--ledger-only")
                self.assertEqual(affidavit["coverage"]["excluded_by_report"], 1)
                food = [g for g in affidavit["groups"] if g["by"]["affidavit_line"] == "Groceries"]
                self.assertEqual({g["unit"]: g["net"] for g in food}, {"USD": "-40.10", "EUR": "-3.25"})
                rows = self.command(ws, "package", "rows", "accounting", "transactions", "--where", "payee~MARKET",
                                    "--since", "2026-02-02", "--until", "2026-02-02")["rows"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["fields"]["category"], "Food")
                self.assertTrue(rows[0]["origin"].endswith("#row:2"))
                trace = self.command(ws, "trace", rows[0]["id"])
                self.assertIn(rows[0]["origin"], trace["made_from"])
                self.assertEqual(trace["state"]["fields"]["debits"], "40.10")
                self.assertEqual(food[0]["rows"][0]["value"], food[0]["net"])
                hidden = self.command(ws, "package", "report", "accounting", "transactions", "monthly", "--for-export", "--ledger-only")
                self.assertFalse(hidden["groups"] or hidden["issues"])
                self.assertNotIn("Checking", json.dumps(hidden))
                for boundary in ("ai", "local"):
                    answer = json.loads(mcp.call(ws, "package_rows", {"package": "accounting", "dataset": "transactions"}, boundary))
                    self.assertFalse(answer["rows"])
                    request = {"id": 1, "method": "tools/call", "params": {"name": "records", "arguments": {"type": "bank_entries"}}}
                    response = json.loads(mcp.handle(ws, request, boundary))["result"]
                    self.assertFalse(response["isError"])
                    self.assertNotIn("Test market", response["content"][0]["text"])
                workspace.set_fence_policy(ws.root, "financial", ["ai", "local"])
                self.command(ws, "package", "remove", "accounting")
                with self.assertRaisesRegex(CollatorError, "not installed"):
                    package_reports.query(ws, "accounting", "transactions")
                self.assertIn("financial", sources.list_sources(ws)[0]["fences"])
                self.command(ws, "package", "install", ROOT / "packages/accounting")
                self.assertEqual(self.command(ws, "package", "report", "accounting", "transactions", "monthly",
                                               "--for-export", "--ledger-only")["groups"], result["groups"])
                self.assertFalse(records.verify_log(ws))

    def test_one_day_written_two_ways_is_one_rate(self):
        ws = workspace.init(self.root / "rates", "basic")
        packages.install(ws, ROOT / "packages/accounting")
        packages.install(ws, ROOT / "packages/statement-ledger")
        rates = self.csv("rates.csv", ["date", "from", "to", "rate", "kind"], [
            ["2/1/2026", "EUR", "USD", "1.10", "official"],
            ["02/01/2026", "EUR", "USD", "1.15", "official"],
            ["2026-02-01", "EUR", "USD", "1.20", "official"],
        ])
        self.command(ws, "package", "import", "statement-ledger", "fx_rates", rates, "--why", "invented rates")
        out = package_reports.query(ws, "statement-ledger", "fx_rates")
        self.assertEqual(out["coverage"]["issues"], 3)
        self.assertTrue(all("Repeated declared key" in " ".join(i["reasons"]) for i in out["issues"]))


if __name__ == "__main__":
    unittest.main()
