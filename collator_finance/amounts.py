"""The exact signed amount of an Accounting transaction."""
from collator import package_reports


def transaction_amount(fields):
    """The amount, whether the table gives it in one signed column or in two directional ones."""
    return package_reports._measure(fields, {"field": "amount", "plus": "credit", "minus": "debit"})
