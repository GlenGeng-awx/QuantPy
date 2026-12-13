from collections import deque, namedtuple
from transactions.types import BUY, SELL

StockEntry = namedtuple('StockEntry', ['date', 'side', 'price', 'num', 'fee'])
StockSaleMatch = namedtuple('StockSaleMatch', ['sale_id', 'sell_entry', 'qty', 'realized'])


class StockLot:

    def __init__(self, buy_entry):
        self.buy_entry = buy_entry
        self.remaining = buy_entry.num
        self.sale_matches = []  # StockSaleMatch records for this lot.


# (stock,)
class StockLots:

    def __init__(self, stock_name, close_price, close_date):
        self.stock_name = stock_name
        self.close_price = close_price
        self.close_date = close_date
        self.entries = []

    def add(self, date, side, price, num, fee):
        self.entries.append(StockEntry(date, side, price, num, fee))

    @property
    def total_fees(self):
        return sum(entry.fee for entry in self.entries)

    @property
    def lots(self):
        lots = []
        open_lots = deque()
        sale_id = 0
        # Stable sorting preserves ledger order for same-day trades.
        for entry in sorted(self.entries, key=lambda entry: entry.date):
            if entry.side == BUY:
                lot = StockLot(entry)
                lots.append(lot)
                open_lots.append(lot)
                continue
            sale_id += 1
            to_sell = entry.num
            while to_sell > 0:
                if not open_lots:
                    raise ValueError(f"{self.stock_name} {entry.date}: unmatched sell ({to_sell})")
                lot = open_lots[0]
                qty = min(lot.remaining, to_sell)
                realized = (entry.price - lot.buy_entry.price) * qty

                sale_match = StockSaleMatch(sale_id, entry, qty, realized)
                lot.sale_matches.append(sale_match)
                lot.remaining -= qty

                if lot.remaining == 0:
                    open_lots.popleft()
                to_sell -= qty

        return lots

    @property
    def num(self):
        return sum(lot.remaining for lot in self.lots)

    @property
    def cost(self):
        num = self.num
        if num == 0:
            return 0.0
        outflow = sum(entry.price * entry.num for entry in self.entries if entry.side == BUY)
        inflow = sum(entry.price * entry.num for entry in self.entries if entry.side == SELL)
        return (outflow - inflow) / num

    @property
    def pnl(self):
        """Return realized and unrealized P&L using FIFO."""
        realized = unrealized = 0
        for lot in self.lots:
            for sale_match in lot.sale_matches:
                realized += sale_match.realized
            if lot.remaining:
                unrealized += (self.close_price - lot.buy_entry.price) * lot.remaining

        return realized, unrealized
