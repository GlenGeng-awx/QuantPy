from collections import deque, namedtuple
from transactions.types import BUY, SELL, CALL, PUT

OptionEntry = namedtuple('OptionEntry', ['date', 'side', 'status', 'price', 'num', 'fee'])
OptionCloseMatch = namedtuple('OptionCloseMatch', ['close_entry', 'qty', 'realized'])


class OptionLot:

    def __init__(self, open_entry):
        self.open_entry = open_entry
        self.remaining = open_entry.num
        self.close_matches = []


# (stock, CALL/PUT, expire, strike)
class OptionContract:

    def __init__(self, stock_name, option_type, expire, strike):
        self.stock_name = stock_name
        self.option_type = option_type
        self.expire = expire
        self.strike = strike
        self.entries = []

    def add(self, date, side, status, price, num, fee):
        self.entries.append(OptionEntry(date, side, status, price, num, fee))

    @property
    def total_fees(self):
        return sum(entry.fee for entry in self.entries)

    @property
    def strategy(self):
        return strategy_name(self.option_type, self.entries[0].side)

    @property
    def num(self):
        open_side = self.entries[0].side
        opened = sum(entry.num for entry in self.entries if entry.side == open_side)
        closed = sum(entry.num for entry in self.entries if entry.side != open_side)
        return opened - closed

    @property
    def closed(self):
        return self.entries and self.num == 0

    @property
    def lots(self):
        open_side = self.entries[0].side
        sign = 1 if open_side == SELL else -1

        lots = []
        open_lots = deque()
        for entry in self.entries:
            if entry.side == open_side:
                lot = OptionLot(entry)
                lots.append(lot)
                open_lots.append(lot)
                continue
            to_close = entry.num
            while to_close > 0:
                if not open_lots:
                    raise ValueError(
                        f"{self.stock_name} {self.expire} {self.option_type} {self.strike} "
                        f"{entry.date}: unmatched option close ({to_close})"
                    )
                lot = open_lots[0]
                qty = min(lot.remaining, to_close)
                realized = sign * (lot.open_entry.price - entry.price) * qty * 100

                close_match = OptionCloseMatch(entry, qty, realized)
                lot.close_matches.append(close_match)
                lot.remaining -= qty

                if lot.remaining == 0:
                    open_lots.popleft()
                to_close -= qty

        return lots

    @property
    def pnl(self):
        """Return realized P&L and signed open entry premium."""
        sign = 1 if self.entries[0].side == SELL else -1
        realized_pnl = 0.0
        open_premium = 0
        for lot in self.lots:
            for close_match in lot.close_matches:
                realized_pnl += close_match.realized
            if lot.remaining:
                open_premium += lot.open_entry.price * lot.remaining

        return realized_pnl, sign * open_premium * 100


class OptionContracts:

    def __init__(self):
        self._contracts = {}  # contract_tuple -> [OptionContract, ...]

    def add(self, contract, date, side, status, price, num, fee):
        contracts = self._contracts.setdefault(contract, [])
        if not contracts or contracts[-1].closed:
            contracts.append(OptionContract(*contract))
        contracts[-1].add(date, side, status, price, num, fee)

    def __iter__(self):
        for contracts in self._contracts.values():
            yield from contracts

    @property
    def realized_pnl(self):
        total = 0
        for option in self:
            total += option.pnl[0]
        return total

    @property
    def open_premium(self):
        total = 0
        for option in self:
            total += option.pnl[1]
        return total

    @property
    def total_fees(self):
        total = 0
        for option in self:
            total += option.total_fees
        return total


def strategy_name(option_type, side):
    return {
        (PUT, SELL): 'CSP',
        (PUT, BUY): 'Protect Put',
        (CALL, SELL): 'CC',
        (CALL, BUY): 'Long Call',
    }[(option_type, side)]
