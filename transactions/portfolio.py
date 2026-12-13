from fundamental.data import get_last_close
from transactions.book import BOOK_HK, BOOK_US, BOOK_CN
from transactions.option import OptionContracts
from transactions.stock import StockLots


class Position:

    def __init__(self, stock_name, close_price, close_date):
        self.stock_name = stock_name
        self.stock = StockLots(stock_name, close_price, close_date)
        self.options = OptionContracts()

    def add(self, entry):
        date, side, status, contract, price, num, fee = entry
        if len(contract) == 1:
            self.stock.add(date, side, price, num, fee)
        else:
            self.options.add(contract, date, side, status, price, num, fee)

    @property
    def is_open(self):
        if self.stock.num != 0:
            return True
        for option in self.options:
            if not option.closed:
                return True
        return False

    @property
    def cost_with_options(self):
        if self.stock.num == 0:
            return 0.0
        return self.stock.cost - self.options.realized_pnl / self.stock.num


class Portfolio:

    def __init__(self, book, currency='USD'):
        self.currency = currency
        self.positions = {}

        for entry in book:
            stock_name = entry[3][0]
            if stock_name not in self.positions:
                close_date, close_price = get_last_close(stock_name)
                self.positions[stock_name] = Position(stock_name, close_price, close_date)
            self.positions[stock_name].add(entry)

    def open_positions(self):
        return [name for name, position in self.positions.items() if position.is_open]


class PortfolioGroup:

    def __init__(self):
        self.portfolios = [
            Portfolio(BOOK_HK, 'HKD'),
            Portfolio(BOOK_US, 'USD'),
            Portfolio(BOOK_CN, 'CNY'),
        ]

    def open_positions(self):
        names = []
        for pf in self.portfolios:
            names.extend(pf.open_positions())
        return names


def get_current_positions():
    pg = PortfolioGroup()
    return pg.open_positions()
