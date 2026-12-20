"""A workspace holding the invented lifecycle of `finance_lifecycle.json`."""
import json

from collator import package_tables, packages, workspace

from _addon import ROOT


FIXTURE = ROOT / "tests/finance_lifecycle.json"
KEYS = {
    "balances": "balance", "transactions": "transaction_id", "items": "item", "milestones": "milestone",
    "classifications": "decision", "positions": "position", "allocations": "allocation", "transfers": "transfer",
    "obligation_terms": "term", "charges": "charge", "payment_allocations": "allocation", "claims": "claim",
    "claim_amounts": "entry", "credit_adjustments": "credit",
}


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def build(root, fixture):
    ws = workspace.init(root / "invented-matter", "court-matter")
    here = packages.offered()
    for package in fixture["packages"]:
        packages.install(ws, here[package][1], why="Invented lifecycle acceptance")
    for package, datasets in fixture["datasets"].items():
        for dataset, input_rows in datasets.items():
            key = KEYS[dataset]
            rows = []
            for index, input_row in enumerate(input_rows, 1):
                row = dict(input_row)
                row["id"] = row.get("id") or f"{dataset}-{index}"
                expect(row.get(key) is not None, f"{dataset} row {index} lacks {key}")
                rows.append(row)
            path = root / f"{package}-{dataset}.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            package_tables.import_table(ws, package, dataset, path, table=f"{package}_{dataset}",
                                        why="Invented lifecycle acceptance")
    expect({p["id"] for p in packages.installed(ws)} == set(fixture["packages"]), "Package activation differs from the fixture")
    return ws
