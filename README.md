# Collator Finance

An add-on for [Collator](https://github.com/haedolabs/collator), by [Haedo Labs™](https://haedolabs.com/). It reads bank and card statements against their originals, keeps a ledger in statement order, matches transfers and checks, and reports balances and cash flow, with every figure traced to the printed line it came from. Everything runs on your own computer.

It organizes records. It gives no financial, tax, or legal advice.

<a href="docs/shots/records.webp"><img src="docs/shots/records.webp" width="49%" alt="Collator's page: every entry of a statement export, each tied to the file it came from"></a>
<a href="docs/shots/report.webp"><img src="docs/shots/report.webp" width="49%" alt="A terminal: a statement export taken in, and its months totaled"></a>

Example data, in version 1.0.0.

## Add it

Needs Collator 0.42.0 or later.

```sh
git clone https://github.com/haedolabs/collator-finance
collator addon add collator-finance
collator package install accounting -w ~/Studies/finances
```

Then take in a statement export and report on it:

```sh
collator package import accounting transactions ./statement.csv --set account=Checking --set currency=USD --why "Statement export" -w ~/Studies/finances
collator package report accounting transactions monthly --ledger-only -w ~/Studies/finances
```

## What it adds

- **[Packages](packages/README.md):** Accounting, the Statement Ledger, Financial Chronology, the formats of twenty institutions' statements and exports, and the visible parts of a check.
- **`collator statement-register`, `statement-ledger`, `daily-balances`, and `household-cashflow`:** which periods your statements cover, each entry in statement order, exact daily balances, and cash movement across accounts. [The statement ledger](docs/STATEMENT-LEDGER.md).
- **`collator activity-report` and `workbook-sync`:** the results arranged for a report, and an edited workbook compared with the ledger.
- **`collator financial-schedule` and `expert-reconciliation`:** [a chronology arranged as a schedule](docs/FINANCIAL-SCHEDULES.md), and a reported figure compared with the statements.
- **`collator candidate`:** [suggested labels and categories](docs/CANDIDATES.md), which nothing applies until you record them.
- **Transfers and checks in `collator leads`:** an outflow and its inflow in another account, and a check and the entry it was posted as, each proposed first and confirmed by you.

A total is withheld when something could still change it, and says what. What changed: [CHANGES.md](CHANGES.md).

`bin/test` runs the tests, with Collator's checkout beside this one or named by `COLLATOR_ROOT`.

MIT licensed. The institutions named in the format packages are not affiliated with it.
