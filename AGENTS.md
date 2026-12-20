# Collator Finance

[By Haedo Labs™.](https://haedolabs.com/) Keep the maker's mark in all display names and credits. An add-on for Collator: statements, ledgers, transfers, and balances. The overview is `README.md`.

Collator's own `AGENTS.md` and its rules hold here too: originals are never changed, every figure names its places, nothing fenced reaches an assistant, an unknown is never a zero, and nothing is ever financial or legal advice. Collator's checkout sits beside this one, or `COLLATOR_ROOT` names it.

## Where things are

- `addon.json` says what it provides and the earliest Collator it works with. `collator_finance/hooks.py` is what Collator calls; `link_rules.py` checks and proposes the two kinds of relationship, and `posting_dates.py` reads the dates of Accounting transactions. How add-ons work: Collator's `docs/ADDONS.md`.
- Statement ledger: `packages/statement-ledger/`, entity and account registration, period locks, non-evidence plugs, and reviewed items; `packages/check-images/`, visible check attributes; `collator_finance/statement_register.py` and `collator_finance/cli_statement_register.py`, account periods, exact continuity checks, gaps, and monthly coverage; `collator_finance/statement_ledger.py` and `collator_finance/cli_statement_ledger.py`, statement-ordered rows, original places, statement amounts, and unaccounted originals; `collator_finance/daily_balances.py` and `collator_finance/cli_daily_balances.py`, exact daily balances and monthly cashflow; `collator_finance/transfer_matching.py`, checked transfer pairs and measured same-day and delayed leads; `collator_finance/item_matching.py`, exact check and deposit item leads, export item details, and unlinked items; `collator_finance/category_rules.py` and `collator_finance/candidate_categories.py`, taxonomy-backed assignments, fixed-condition category rules, custom fields, and unpersisted category candidates; `collator_finance/story_matching.py`, stories through existing labels; `collator_finance/base_currency.py`, exact-date rates and base-currency conversion; `collator_finance/activity_report.py` and `collator_finance/cli_activity_report.py`, stable activity sections and evidence lists; `collator_finance/workbook_sync.py` and `collator_finance/cli_workbook_sync.py`, read-only workbook comparison and review batches (`docs/STATEMENT-LEDGER.md`).
- Household workpapers: `collator_finance/household_cashflow.py` calculates scoped cash flow from statement controls, original postings, and reviewed transfer pairs. `collator_finance/expert_reconciliation.py` compares it with a quoted schedule line, and `collator_finance/expert_findings.py` identifies missing records and unresolved judgments. `docs/STATEMENT-LEDGER.md` describes both person-only commands.
- Financial Chronology: `packages/financial-chronology/` and its `CONTRACT.md`; `collator_finance/financial_chronology.py`, the projection; `financial_series.py`, values by day, month, and year; `financial_catalog.py`, `financial_query.py`, `financial_obligations.py`, `financial_reversals.py`, `award_performance.py`, `property_tracing.py`, and `series_tracing.py`, the parts it is asked for; `financial_schedule.py`, its arrangement as tables (`docs/FINANCIAL-SCHEDULES.md`). A field's own section of a series comes from an add-on that builds on this one (`financial_section` in its hooks); nothing here names one.
- `packages/`: the packages, each with its own version. The formats of statements hold declarations only. Comparing a report with printed originals is Collator's own work (`collator/reconciliation.py`).
- One grammar reads every amount (`collator.totals.amount`), and a sum keeps every digit (`totals.exact_sum`).
- What a command writes to a workspace's log keeps its form, since workspaces made before this add-on hold it.

## Test it

- `bin/test` runs the suite on both Pythons that Collator supports. Where the local-models hub is installed, it waits for the hub's heavy-run queue.
- Time the ledger: `tests/bench_statement_ledger.py`, with Collator, its `tests` folder, and this folder on `PYTHONPATH`.
- A change here can reach an add-on that builds on it: run its tests as well.

## Versions

The add-on's version is in `addon.json`, each package's in its `package.json`. A change to what either does raises its number, with a line in `CHANGES.md`, and a package's number in `packages/README.md`. When it needs something new of Collator, raise `collator` in `addon.json` as well.

## Never in this repository

Real records of any kind, a real person's name, any machine's paths, and narration. Tests use invented statements. Notes for one machine go in `AGENTS.local.md`, which git ignores.
