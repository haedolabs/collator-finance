"""The statement and order formats: their exact references, signs, and what each asks for."""
import json
import tempfile
import unittest
from pathlib import Path

from collator import CollatorError, document_formats, packages, workspace
from _addon import ROOT, TempCache


class BundledFormatTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cache = TempCache().__enter__()
        self.addCleanup(cache.__exit__, None, None, None)
        self.root = Path(tmp.name)
        self.ws = workspace.init(self.root / "ws", "basic")

    def test_table_maps_and_conflicts_are_explicit(self):
        packages.install(self.ws, ROOT / "packages/accounting")
        packages.install(self.ws, ROOT / "packages/apple-card-statements")
        ver = packages.get(self.ws, "apple-card-statements")["version"]
        item = document_formats.apply(self.ws, {"source": "src-0123456789ab", "series": "apple",
                                                "format": f"apple-card-statements@{ver}:csv_v1"})
        self.assertEqual(item["amount_sign"], -1)
        self.assertEqual(item["date_format"], "mdy")
        self.assertEqual(item["map"]["date"], "Transaction Date")
        with self.assertRaises(CollatorError):
            document_formats.apply(self.ws, {"format": f"apple-card-statements@{ver}:csv_v1", "amount_sign": 1})
        with self.assertRaises(CollatorError):
            document_formats.apply(self.ws, {"format": f"apple-card-statements@{ver}:csv_v1", "date_format": "dmy"})
        with self.assertRaises(CollatorError):
            document_formats.apply(self.ws, {"format": f"apple-card-statements@{ver}:monthly_native_v1"})

    def test_proven_apple_native_variants_have_exact_stable_references(self):
        packages.install(self.ws, ROOT / "packages/accounting")
        packages.install(self.ws, ROOT / "packages/apple-card-statements")
        ver = packages.get(self.ws, "apple-card-statements")["version"]
        for name in ("monthly_without_installments_v1", "bundled_without_installments_v1", "monthly_installments_v1"):
            spec = document_formats.get(self.ws, f"apple-card-statements@{ver}:" + name)
            self.assertEqual(spec["status"], "stable")
            self.assertEqual(spec["amount_sign"], -1)
            self.assertTrue(spec["allow_preceding_entries"])
            self.assertIn("line_groups", spec["layout"])
            self.assertEqual(spec["layout"]["join_fields"], {"description": ["description", "description_suffix"]})
        financed = document_formats.get(self.ws, f"apple-card-statements@{ver}:monthly_installments_v1")
        self.assertIn("financed", {group["name"] for group in financed["layout"]["net_controls"]})

    def test_amex_mixed_csv_requires_proven_card_selection(self):
        packages.install(self.ws, ROOT / "packages/accounting")
        packages.install(self.ws, ROOT / "packages/american-express-statements")
        fmt = "american-express-statements@1.2.0:mixed_csv_v1"
        base = {"source": "src-0123456789ab", "series": "card", "format": fmt}
        for selection in (None, {}, {"Card Member": "Invented Person"},
                          {"Card Member": "Invented Person", "Account #": " "},
                          {"Card Member": "Invented Person", "Account #": "-1001"}):
            with self.subTest(selection=selection):
                item = dict(base)
                if selection is not None:
                    item["select"] = selection
                if selection == {"Card Member": "Invented Person", "Account #": "-1001"}:
                    applied = document_formats.apply(self.ws, item)
                    self.assertEqual(applied["select"], selection)
                else:
                    with self.assertRaisesRegex(CollatorError, "exact nonempty selection"):
                        document_formats.apply(self.ws, item)

    def test_amazon_successor_is_candidate_only_and_old_reference_stays_addressable(self):
        packages.install(self.ws, ROOT / "packages/accounting")
        current = packages.check(ROOT / "packages/amazon-order-records")
        self.assertEqual(current["version"], "1.1.0")
        self.assertEqual(current["capabilities"]["document_formats"]["orders_csv_v1"]["status"], "candidate")
        old = json.loads(json.dumps(current))
        old["version"] = "1.0.0"
        old["capabilities"]["document_formats"]["orders_csv_v1"]["status"] = "stable"
        old_path = self.root / "amazon-old.json"
        old_path.write_text(json.dumps(old), encoding="utf-8")
        packages.install(self.ws, old_path)
        self.assertEqual(document_formats.get(self.ws, "amazon-order-records@1.0.0:orders_csv_v1")["status"], "stable")
        packages.install(self.ws, ROOT / "packages/amazon-order-records")
        with self.assertRaisesRegex(CollatorError, "candidate"):
            document_formats.get(self.ws, "amazon-order-records@1.1.0:orders_csv_v1")
        found = document_formats.candidates(self.ws, "orderId,date,total,refundAmount\nO-1,2090-01-01,10.00,0.00\n")
        amazon = next(row for row in found if row["format"] == "amazon-order-records@1.1.0:orders_csv_v1")
        self.assertEqual(amazon["status"], "candidate")

    def test_format_packs_are_versioned_and_explicit(self):
        bundled = [manifest for manifest in [packages.check(folder.parent) for folder in (ROOT / "packages").glob("*/package.json")] if "document_formats" in manifest["capabilities"]]
        self.assertGreaterEqual(len(bundled), 20)
        for manifest in bundled:
            self.assertTrue(manifest["version"])
            for spec in manifest["capabilities"]["document_formats"].values():
                self.assertIn(spec["status"], ("stable", "candidate"))
                if spec["status"] == "stable":
                    self.assertTrue({"table", "layout"} & spec.keys())
                    if "layout" in spec:
                        self.assertTrue(spec["layout"].get("net_controls") or {
                            "increases", "decreases",
                        } <= spec["layout"]["controls"].keys())

    def test_layouts_not_yet_proven_stay_candidates(self):
        native = packages.check(ROOT / "packages/apple-card-statements")["capabilities"]["document_formats"]
        self.assertEqual(native["monthly_native_v1"]["status"], "candidate")
        self.assertEqual(native["bundled_native_v1"]["status"], "candidate")


if __name__ == "__main__":
    unittest.main()
