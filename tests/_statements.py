"""Invented statements, a working ledger, and the accounts they belong to."""
import json
from decimal import Decimal

from collator import package_tables, packages, sources, workspace
from collator_finance import ROOT


class Fixture:
    def __init__(self, base, profile, *, fenced_csv=False, invalid_registration=False):
        self.ws = workspace.init(base / profile, profile)
        packages.install(self.ws, ROOT / "packages/accounting")
        packages.install(self.ws, ROOT / "packages/statement-ledger")
        self.base = base
        self.sources = {}
        self.inventories = {}

        entities = base / f"entities-{profile}.csv"
        entities.write_text("entity,name,kind,note\naster,Aster Vale,person,Invented holder\n", encoding="utf-8")
        package_tables.import_table(
            self.ws, "statement-ledger", "entities", entities, table="invented_entities", why="invented entities",
        )
        accounts = base / f"accounts-{profile}.csv"
        checking_type = "unknown-type" if invalid_registration else "checking"
        checking_sign = "0" if invalid_registration else "1"
        checking_opened = "not-a-date" if invalid_registration else "01/01/2090"
        accounts.write_text(
            "account,currency,name,type,statement_sign,entity,institution,number,opened,closed,note\n"
            f"Checking,USD,Household checking,{checking_type},{checking_sign},aster,Invented Bank,x1234,{checking_opened},,\n"
            "Savings,USD,Reserve savings,savings,-1,aster,Invented Bank,x5678,,,\n"
            "Card,USD,Everyday card,credit_card,-1,aster,Invented Card,x9012,,08/31/2090,\n",
            encoding="utf-8",
        )
        package_tables.import_table(
            self.ws, "statement-ledger", "accounts", accounts, table="invented_accounts", why="invented accounts",
        )

        specifications = [
            ("checking_jan", "Checking", "2090-01-15", "50.00", "CHECK-JAN", "100.00", "150.00"),
            ("checking_feb", "Checking", "2090-02-15", "50.00", "CHECK-FEB", "140.00", "190.00"),
            ("checking_apr", "Checking", "2090-04-15", "50.00", "CHECK-APR", "190.00", "240.00"),
            ("savings_jan", "Savings", "2090-01-20", "50.00", "SAVE-JAN", "0.00", "50.00"),
            ("savings_feb", "Savings", "2090-02-20", "25.00", "SAVE-FEB", "50.00", "75.00"),
            ("savings_apr", "Savings", "2090-04-10", "25.00", "SAVE-APR", "75.00", "100.01"),
            ("card_jun", "Card", "2090-06-15", "-20.00", "CARD-JUN", "0.00", "-20.00"),
            ("card_jul", "Card", "2090-07-15", "-30.00", "CARD-JUL", "-20.00", "-50.00"),
            ("card_aug", "Card", "2090-08-15", "-40.00", "CARD-AUG", "-50.00", "-90.00"),
        ]
        declarations = {}
        working_rows = []
        for key, account, day, amount, memo, opening, closing in specifications:
            month = day[5:7]
            text = self.statement(account, day, amount, memo, opening, closing, malformed=key == "card_jul")
            self.sources[key] = self.register(f"{account.lower()}-{day[:7]}.txt", text)
            declarations[key] = self.declaration(
                self.sources[key], account.lower(), account, day[:7] + "-01", self.month_end(day), amount,
                amount_sign=-1 if account == "Card" else 1,
            )
            working_amount = amount[1:] if account == "Card" else amount
            working_rows.append([key, day, account, "USD", working_amount, memo, "Aster"])

        csv_text = "Posted,Net,Memo\n2090-09-15,12.50,CSV-SEP\n"
        self.sources["csv"] = self.register(
            "unregistered.csv", csv_text, fences=["financial"] if fenced_csv else [],
        )
        declarations["csv"] = {
            "source": self.sources["csv"], "series": "unregistered", "since": "2090-09-01", "until": "2090-09-30",
            "map": {"date": "Posted", "amount": "Net", "description": "Memo"},
            "set": {"account": "Unregistered", "currency": "USD"},
        }
        working_rows.append(["csv", "2090-09-15", "Unregistered", "USD", "12.50", "CSV-SEP", "Aster"])

        ledger = base / f"ledger-{profile}.csv"
        ledger.write_text(
            "id,date,account,currency,amount,description,owner\n"
            + "".join(",".join(row) + "\n" for row in working_rows),
            encoding="utf-8",
        )
        package_tables.import_table(
            self.ws, "accounting", "transactions", ledger, table="invented_ledger", why="invented statement ledger",
        )

        checking_plan = self.plan(
            "2090-01-01", "2090-04-30", {"checking": ("Checking", "USD")},
            [self.with_period(declarations["checking_jan"], "2090-01-01", "2090-01-31"),
             self.with_period(declarations["checking_feb"], "2090-02-01", "2090-02-28"),
             self.with_period(declarations["checking_apr"], "2090-04-01", "2090-04-30")],
        )
        self.inventories["checking"] = self.register("checking-inventory.json", json.dumps(checking_plan))
        self.inventories["duplicate"] = self.register("checking-duplicate.json", json.dumps(checking_plan, indent=2))
        self.inventories["overlap"] = self.register(
            "checking-overlap.json",
            json.dumps(self.plan(
                "2090-04-15", "2090-04-30", {"checking": ("Checking", "USD")},
                [self.with_period(declarations["checking_apr"], "2090-04-15", "2090-04-30")],
            )),
        )
        self.inventories["savings_early"] = self.register(
            "savings-early.json",
            json.dumps(self.plan(
                "2090-01-01", "2090-02-28", {"savings": ("Savings", "USD")},
                [self.with_period(declarations["savings_jan"], "2090-01-01", "2090-01-31"),
                 self.with_period(declarations["savings_feb"], "2090-02-01", "2090-02-28")],
            )),
        )
        self.inventories["savings_late"] = self.register(
            "savings-late.json",
            json.dumps(self.plan(
                "2090-04-01", "2090-04-30", {"savings": ("Savings", "USD")},
                [self.with_period(declarations["savings_apr"], "2090-04-01", "2090-04-30")],
            )),
        )
        self.inventories["card"] = self.register(
            "card-inventory.json",
            json.dumps(self.plan(
                "2090-06-01", "2090-08-31", {"card": ("Card", "USD")},
                [self.with_period(declarations["card_jun"], "2090-06-01", "2090-06-30"),
                 self.with_period(declarations["card_jul"], "2090-07-01", "2090-07-31"),
                 self.with_period(declarations["card_aug"], "2090-08-01", "2090-08-31")],
            )),
        )
        self.inventories["csv"] = self.register(
            "csv-inventory.json",
            json.dumps(self.plan(
                "2090-09-01", "2090-09-30", {"unregistered": ("Unregistered", "USD")}, [declarations["csv"]],
            )),
        )

    @staticmethod
    def month_end(day):
        return {"01": "2090-01-31", "02": "2090-02-28", "04": "2090-04-30", "06": "2090-06-30",
                "07": "2090-07-31", "08": "2090-08-31"}[day[5:7]]

    def register(self, name, text, fences=()):
        path = self.base / name
        path.write_text(text, encoding="utf-8")
        return sources.add_paths(self.ws, [path], fences=list(fences)).added[0]["id"]

    @staticmethod
    def statement(account, day, amount, memo, opening, closing, malformed=False):
        value = Decimal(amount)
        increases = amount if value > 0 else "0.00"
        decreases = format(abs(value), ".2f") if value < 0 else "0.00"
        return (
            f"Account: {account}\n{day} {amount} {memo}\n"
            f"Increases: {increases}\nDecreases: {decreases}\nCount: 1\n"
            f"Opening: {opening}\nClosing: {closing}\n" + ("UNDECLARED LINE\n" if malformed else "")
        )

    @staticmethod
    def layout():
        amount = r"(?P<value>[-.\d]+)"
        return {
            "entry": r"(?P<Day>\d{4}-\d{2}-\d{2}) (?P<Amount>[-.\d]+) (?P<Memo>.+)",
            "ignore": [],
            "context": {"account": r"Account: (?P<value>.+)"},
            "controls": {
                "increases": "Increases: " + amount, "decreases": "Decreases: " + amount,
                "count": "Count: " + amount, "opening": "Opening: " + amount, "closing": "Closing: " + amount,
            },
        }

    def declaration(self, source, series, account, since, until, amount, amount_sign=1):
        return {
            "source": source, "series": series, "since": since, "until": until,
            "map": {"date": "Day", "amount": "Amount", "description": "Memo"},
            "set": {"account": account, "currency": "USD"}, "layout": self.layout(), "amount_sign": amount_sign,
        }

    @staticmethod
    def with_period(declaration, since, until):
        return {**declaration, "since": since, "until": until}

    @staticmethod
    def plan(since, until, accounts, declarations):
        return {
            "schema_version": 1, "package": {"id": "accounting", "version": "1.1.0"},
            "dataset": "transactions", "report": "monthly", "since": since, "until": until,
            "coverage": {series: {"account": account, "currency": currency}
                         for series, (account, currency) in accounts.items()},
            "identify_by": ["description"], "sources": declarations,
        }

    def request(self, **changes):
        request = {"since": "2090-01-01", "until": "2090-12-31", "check": False}
        request.update(changes)
        return request
