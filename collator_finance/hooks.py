"""What Collator calls (`collator/addons.py`): the commands, and the checks of what this add-on declares."""
from __future__ import annotations


def add_parsers(sub, common, workspace_of):
    from . import (
        cli_activity_report, cli_candidates, cli_daily_balances, cli_expert_reconciliation, cli_financial_schedule,
        cli_household_cashflow, cli_statement_ledger, cli_statement_register, cli_workbook_sync,
    )

    for commands in (cli_candidates, cli_financial_schedule, cli_statement_register, cli_statement_ledger, cli_household_cashflow,
                     cli_expert_reconciliation, cli_daily_balances, cli_activity_report, cli_workbook_sync):
        commands.add_parsers(sub, common, workspace_of)


def link_rule(rtype):
    from .link_rules import BY_TYPE

    return BY_TYPE[rtype]


def lead_rule(kind):
    from .link_rules import BY_KIND

    return BY_KIND[kind]


def dataset_rule(package, dataset):
    from .posting_dates import PostingDates

    return PostingDates()
