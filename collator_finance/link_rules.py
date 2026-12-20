"""The two kinds of relationship this add-on declares, and how the leads of each are found and settled."""
from __future__ import annotations

from collator.addons import LeadRule, LinkRule

from . import item_matching, transfer_matching


def _entries(entries, rtype):
    """Confirmed relationships of this kind among log entries not written yet."""
    return [e for e in entries if e.get("op") == "relate" and e.get("type") == rtype and not e.get("lead")]


class TransferPairs(LinkRule, LeadRule):
    """Two rows of Accounting transactions that are one transfer, the outflow first."""

    def check(self, ws, start, end, *, ignore_id=None, require_unique=True, respect_ai=True):
        transfer_matching.check_pair(ws, start, end, ignore_id=ignore_id, require_unique=require_unique, respect_ai=respect_ai)

    def clash(self, ws, start, end, entries):
        if any({start, end} & {e.get("from"), e.get("to")} for e in _entries(entries, transfer_matching.TYPE)):
            return "A confirmed transfer pair must be one to one: one of these rows already has a confirmed transfer pair."
        return None

    def find(self, ws, kind):
        return transfer_matching.find(ws, kind)

    def choose(self, ws, kind, found, kept, by_measure):
        from collator import leads

        own = f"rule:{leads.rule_name(kind)}#"
        elsewhere = {end for pair, src, dst in transfer_matching.live_pairs(ws) if not pair.startswith(own) for end in (src, dst)}
        preserved = [m for m in found if m in kept and m[1] not in elsewhere and m[2] not in elsewhere]
        locked = elsewhere | {end for _, a, b in preserved for end in (a, b)}
        others = [m for m in found if m not in kept and m[1] not in locked and m[2] not in locked]
        if by_measure:
            other_kind = next(k for k in transfer_matching.KINDS if k != kind)
            rejected = {tuple(v["link"]) for v in leads.verdicts(ws, other_kind) if v["verdict"] == "no"}
            blocked = {end for _, a, b in transfer_matching.find(ws, other_kind)
                       if (transfer_matching.TYPE, a, b) not in rejected and a not in locked and b not in locked for end in (a, b)}
            for pair, src, dst, _ in transfer_matching.pair_links(ws):
                if not pair.startswith(own):
                    blocked.update((src, dst))
            others = transfer_matching.unambiguous(others, blocked_endpoints=blocked)
        return sorted(set(preserved) | set(others))

    def check_confirmed(self, ws, chosen):
        from collator.leads import LeadError

        seen, ends = set(), set()
        for rid, (_, a, b) in chosen:
            if rid in seen:
                continue
            seen.add(rid)
            if a in ends or b in ends:
                raise LeadError("Confirmed transfer pairs must be one to one; choose only one pair for each row.")
            ends.update((a, b))
            occupied = transfer_matching.confirmed_endpoints(ws, ignore_id=rid)
            if a in occupied or b in occupied:
                raise LeadError("Confirmed transfer pairs must be one to one; one of these rows already has a confirmed transfer pair.")
            _checked(transfer_matching.check_pair, ws, a, b, ignore_id=rid, require_unique=False)

    def rivals(self, ws, links):
        return [(kind, rivals, "rival of a confirmed one-to-one transfer pair")
                for kind, rivals in sorted(transfer_matching.rivals_by_kind(ws, links).items())]

    def require_unambiguous(self, ws, kind, links):
        transfer_matching.require_unambiguous(links, ws=ws, kind=kind)


class ItemLinks(LinkRule, LeadRule):
    """A reviewed check or deposit item and the Accounting transaction it was posted as."""

    def check(self, ws, start, end, *, ignore_id=None, require_unique=True, respect_ai=True):
        item_matching.check_pair(ws, start, end, ignore_id=ignore_id, require_unique=require_unique, respect_ai=respect_ai)

    def clash(self, ws, start, end, entries):
        check = _is_check(ws, start)
        for e in _entries(entries, item_matching.TYPE):
            if e.get("from") == start:
                return "A confirmed item link must be unique: this item is already confirmed on a transaction."
            if check and e.get("to") == end:
                return "A confirmed check transaction can link to at most one check item."
        return None

    def find(self, ws, kind):
        return item_matching.find(ws)

    def choose(self, ws, kind, found, kept, by_measure):
        from collator import leads

        own = f"rule:{leads.rule_name(kind)}#"
        items, transactions = set(), set()  # taken by a link confirmed already; a transaction takes one check only
        for rel, item, transaction in item_matching.live_links(ws):
            if not rel.startswith(own):
                items.add(item)
                if _is_check(ws, item):
                    transactions.add(transaction)

        def free(link):
            return link[1] not in items and not (link[2] in transactions and _is_check(ws, link[1]))

        preserved = [m for m in found if m in kept and free(m)]
        for _, item, transaction in preserved:
            items.add(item)
            if _is_check(ws, item):
                transactions.add(transaction)
        others = [m for m in found if m not in kept and free(m)]
        if by_measure:
            others = item_matching.unambiguous(ws, others)
        return sorted(set(preserved) | set(others))

    def check_confirmed(self, ws, chosen):
        from collator.leads import LeadError

        seen, items, transactions = set(), set(), set()
        for rid, (_, item, transaction) in chosen:
            if rid in seen:
                continue
            seen.add(rid)
            check = _is_check(ws, item, respect_ai=True)
            if item in items or (check and transaction in transactions):
                raise LeadError("Confirmed item links must be unique; choose only one transaction for each item.")
            items.add(item)
            if check:
                transactions.add(transaction)
            _checked(item_matching.check_pair, ws, item, transaction, ignore_id=rid, require_unique=True)

    def rivals(self, ws, links):
        rivals = item_matching.rivals(ws, links)
        return [(item_matching.KIND, rivals, "rival of a confirmed item link")] if rivals else []

    def require_unambiguous(self, ws, kind, links):
        item_matching.require_unambiguous(ws, links)


def _is_check(ws, item, *, respect_ai=False):
    stored = item_matching._stored_item(ws, item, respect_ai=respect_ai)
    return bool(stored and stored["type"] == "check")


def _checked(check, ws, a, b, **options):
    from collator import CollatorError
    from collator.leads import LeadError

    try:
        check(ws, a, b, respect_ai=True, **options)
    except CollatorError as error:
        raise LeadError(str(error)) from error


TRANSFERS, ITEMS = TransferPairs(), ItemLinks()
BY_TYPE = {transfer_matching.TYPE: TRANSFERS, item_matching.TYPE: ITEMS}
BY_KIND = {**dict.fromkeys(transfer_matching.KINDS, TRANSFERS), item_matching.KIND: ITEMS}
