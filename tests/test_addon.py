"""This add-on as Collator sees it: what its manifest says agrees with its code, its packages, and its documents."""
import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path

from collator import addons, cli, packages, workspace
from _addon import TempCache
from collator_finance import ROOT


class AddOnTests(unittest.TestCase):
    def setUp(self):
        self.cache = TempCache().__enter__()
        self.addCleanup(self.cache.__exit__)
        self.addon, = (a for a in addons.usable() if a.id == "finance")

    def run_(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = cli.main([str(a) for a in argv])
            except SystemExit as e:
                code = e.code or 0
        return code, out.getvalue()

    def test_every_command_it_names_is_there(self):
        for name in self.addon.manifest["commands"]:
            with self.subTest(command=name):
                code, text = self.run_(name, "--help")
                self.assertEqual(code, 0)
                self.assertIn("usage:", text)

    def test_every_relationship_and_lead_it_names_has_a_rule(self):
        for name in self.addon.manifest["relationships"]:
            with self.subTest(relationship=name):
                self.assertIsInstance(addons.load(self.addon).link_rule(name), addons.LinkRule)
        for name in self.addon.manifest["leads"]:
            with self.subTest(lead=name):
                self.assertIsInstance(addons.load(self.addon).lead_rule(name), addons.LeadRule)
        for package, names in self.addon.manifest["datasets"].items():
            for name in names:
                with self.subTest(dataset=name):
                    self.assertIsInstance(addons.load(self.addon).dataset_rule(package, name), addons.DatasetRule)

    def test_every_package_installs_by_name(self):
        waiting = {folder.name: packages.check(folder) for folder in (ROOT / "packages").iterdir() if folder.is_dir()}
        with tempfile.TemporaryDirectory() as tmp:
            ws = workspace.init(Path(tmp) / "ws", "research-archive")
            while waiting:
                ready = [name for name, manifest in waiting.items() if not set(manifest.get("requires") or {}) & set(waiting)]
                self.assertTrue(ready, sorted(waiting))
                for name in ready:
                    with self.subTest(package=name):
                        self.assertEqual(self.run_("package", "install", name, "-w", ws.root)[0], 0)
                    del waiting[name]

    def test_documents_link_to_files_that_are_there(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("packages/**/*.md"), *ROOT.glob("examples/**/*.md")]:
            for target in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
                target = target.split("#")[0]
                if target and not re.match(r"[a-z]+:", target):
                    with self.subTest(page=str(page.relative_to(ROOT)), target=target):
                        self.assertTrue((page.parent / target).exists())

    def test_the_first_version_in_the_change_list_is_this_one(self):
        self.assertEqual(re.search(r"(?m)^## (\S+?):", (ROOT / "CHANGES.md").read_text(encoding="utf-8"))[1], self.addon.manifest["version"])


if __name__ == "__main__":
    unittest.main()
