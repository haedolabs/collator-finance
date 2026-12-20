"""An assistant's hands on this add-on's leads and links: it judges only what it may see, and confirms nothing."""
import tempfile
import unittest
from pathlib import Path

from collator import leads as L
from collator import package_tables, packages
from collator import records as R
from collator import relations as RL
from collator import sources as S
from collator import tables as TB
from collator import workspace as W
from collator_finance import item_matching
from _addon import PROFILES, ROOT, TempCache, assistant, person


AI_FENCE = {"court-matter": "minor", "research-archive": "identifying"}


class AssistantLinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        cache = TempCache().__enter__()
        self.addCleanup(cache.__exit__, None, None, None)

    def test_assistant_cannot_judge_or_lookup_ai_fenced_leads_across_kinds(self):
        for profile in PROFILES:
            with self.subTest(profile=profile):
                ws = W.init(self.base / f"judge-fence-{profile}", profile)
                packages.install(ws, ROOT / "packages/accounting")
                packages.install(ws, ROOT / "packages/statement-ledger")
                d = self.base / f"judge-fence-in-{profile}"
                d.mkdir()
                (d / "people.csv").write_text("id,name,email\nP1,Robin Vale,robin@example.test\n", encoding="utf-8")
                (d / "zinnia_secret.csv").write_text(
                    "id,text\nZ1,Robin Vale visited the fenced clinic\n", encoding="utf-8",
                )
                (d / "txns.csv").write_text(
                    "id,date,account,currency,amount,description,owner\n"
                    "T1,2090-04-10,Checking,USD,-100.00,TRANSFER OUT,Aster\n"
                    "T2,2090-04-10,Savings,USD,100.00,TRANSFER IN,Aster\n"
                    "T3,2090-04-12,Checking,USD,-45.00,CHECK 104,Aster\n",
                    encoding="utf-8",
                )
                (d / "check.txt").write_text("Check 104 for $45.00 dated 2090-04-10.\n", encoding="utf-8")
                check_sid = S.add_paths(ws, [d / "check.txt"]).added[0]["id"]
                (d / "items.csv").write_text(
                    "id,item,type,number,date,amount,currency,account_number,source_place,status,payee,payor,memo\n"
                    f"I1,CHK-104,check,104,2090-04-10,45.00,USD,0001,{check_sid}#l1,reviewed,Hardware Co,Aster,Supplies\n",
                    encoding="utf-8",
                )
                TB.add_table(ws, d / "people.csv", why="invented people")
                TB.add_table(ws, d / "zinnia_secret.csv", fences=[AI_FENCE[profile]], why="invented fenced table")
                package_tables.import_table(ws, "accounting", "transactions", d / "txns.csv", table="txns", why="invented txns")
                package_tables.import_table(ws, "statement-ledger", "items", d / "items.csv", table="items", why="invented items")
                with person():
                    L.propose(ws, ["about", "transfer_same_day", "item_transaction"])
                    L.set_policy(ws, True, why="allow assistant on visible leads only")
                    about_lid = L._links(ws, "about")[0][0]
                    xfer_lid = L._links(ws, "transfer_same_day")[0][0]
                    item_lid = L._links(ws, "item_transaction")[0][0]

                with assistant():
                    for kind, lid in (
                        ("about", about_lid),
                        ("transfer_same_day", xfer_lid),
                        ("item_transaction", item_lid),
                    ):
                        sample_rows, withheld = L.sample(ws, kind, n=10, seed=1, with_withheld=True)
                        self.assertEqual((sample_rows, withheld), ([], 1))
                        with self.assertRaises(L.LeadError) as lex:
                            L.link_of(ws, lid)
                        self.assertEqual(str(lex.exception), f"No lead {lid}.")
                        for verdict in ("yes", "no"):
                            with self.assertRaises(L.LeadError) as jex:
                                L.judge(ws, [(lid, verdict)], why="assistant probe")
                            self.assertEqual(str(jex.exception), f"No lead {lid}.")
                            self.assertEqual(L.measure(ws, kind)["judged"], 0)

                # Opening only the financial fence allows assistant judging of financial leads,
                # while keeping the profile-fenced about lead blocked.
                W.set_fence_policy(ws.root, "financial", ["export"])
                ws = W.open_workspace(ws.root)
                with assistant():
                    with self.assertRaises(L.LeadError):
                        L.judge(ws, [(about_lid, "yes")], why="still fenced")
                    res = L.judge(ws, [(xfer_lid, "yes"), (item_lid, "yes")], why="visible after override")
                    self.assertEqual(res["transfer_same_day"]["yes"], 1)
                    self.assertEqual(res["item_transaction"]["yes"], 1)
                self.assertEqual(L.measure(ws, "transfer_same_day")["by_assistant"], 1)
                self.assertEqual(L.measure(ws, "item_transaction")["by_assistant"], 1)
                self.assertEqual(L.measure(ws, "about")["judged"], 0)

    def test_assistant_cannot_create_live_financial_links_or_stamp_made_person(self):
        for profile in PROFILES:
            with self.subTest(profile=profile):
                ws = W.init(self.base / f"fin-rel-{profile}", profile)
                packages.install(ws, ROOT / "packages/accounting")
                packages.install(ws, ROOT / "packages/statement-ledger")
                W.set_fence_policy(ws.root, "financial", ["export"])
                ws = W.open_workspace(ws.root)
                d = self.base / f"fin-rel-in-{profile}"
                d.mkdir()
                (d / "txns.csv").write_text(
                    "id,date,account,currency,amount,description,owner\n"
                    "T1,2090-04-10,Checking,USD,-100.00,TRANSFER OUT,Aster\n"
                    "T2,2090-04-10,Savings,USD,100.00,TRANSFER IN,Aster\n"
                    "T3,2090-04-12,Checking,USD,-45.00,CHECK 104,Aster\n",
                    encoding="utf-8",
                )
                (d / "check.txt").write_text("Check 104 for $45.00 dated 2090-04-10.\n", encoding="utf-8")
                check_sid = S.add_paths(ws, [d / "check.txt"]).added[0]["id"]
                (d / "items.csv").write_text(
                    "id,item,type,number,date,amount,currency,account_number,source_place,status,payee,payor,memo\n"
                    f"I1,CHK-104,check,104,2090-04-10,45.00,USD,0001,{check_sid}#l1,reviewed,Hardware Co,Aster,Supplies\n",
                    encoding="utf-8",
                )
                package_tables.import_table(ws, "accounting", "transactions", d / "txns.csv", table="txns", why="invented txns")
                package_tables.import_table(ws, "statement-ledger", "items", d / "items.csv", table="items", why="invented items")
                with person():
                    item_matching.run_number_rule(ws)
                    a = R.create(ws, "event" if profile == "court-matter" else "statement",
                                 {"date": "2090-04-10", "what": "open a"} if profile == "court-matter"
                                 else {"recorded_on": "2090-04-10", "said": "open a"},
                                 [], why="invented open a")
                    b = R.create(ws, "event" if profile == "court-matter" else "statement",
                                 {"date": "2090-04-11", "what": "open b"} if profile == "court-matter"
                                 else {"recorded_on": "2090-04-11", "said": "open b"},
                                 [], why="invented open b")

                with assistant():
                    for rtype, src, dst in (
                        ("transfer_pair", "txns/T1", "txns/T2"),
                        ("item_transaction", "items/I1", "txns/T3"),
                    ):
                        with self.assertRaisesRegex(RL.RelationError, "Only the person"):
                            RL.relate(ws, rtype, src, dst, why="assistant live forge")
                        with self.assertRaisesRegex(RL.RelationError, "Only the person"):
                            RL.relate(ws, rtype, src, dst, made="rule", lead=False, why="assistant rule forge")

                    # Creating an unconfirmed lead is allowed on visible rows, but never stamps made='person' or lead=False.
                    xfer_lead = RL.relate(ws, "transfer_pair", "txns/T1", "txns/T2", lead=True, why="assistant lead")
                    self.assertTrue(xfer_lead["lead"])
                    self.assertEqual(xfer_lead["made"], "assistant")

                    # Ordinary open relationship in assistant mode also never stamps made='person'.
                    open_rel = RL.relate(ws, "same_as", a["id"], b["id"], why="assistant link")
                    self.assertEqual(open_rel["made"], "assistant")
                    self.assertNotEqual(open_rel["made"], "person")

                # Verify log records never stamped made='person' for assistant creations.
                entries = {e.get("record"): e for e in R.read_log(ws) if e.get("op") == "relate"}
                self.assertEqual(entries[xfer_lead["id"]]["made"], "assistant")
                self.assertTrue(entries[xfer_lead["id"]]["lead"])
                self.assertEqual(entries[open_rel["id"]]["made"], "assistant")


if __name__ == "__main__":
    unittest.main()
