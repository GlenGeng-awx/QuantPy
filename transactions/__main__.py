from argparse import ArgumentParser
from datetime import date

from conf import ALL
from transactions.display import (
    display_total_pnl,
    display_open_positions,
    display_by_expire,
    display_by_stock,
)
from transactions.portfolio import PortfolioGroup


def main():
    year = date.today().year
    parser = ArgumentParser(prog="python3 -m transactions")
    parser.add_argument("--start-year", type=int, default=year - 2,
                        help="first year in realized columns and stock sales detail")
    parser.add_argument("--by-expire", action="store_true", help="show only the expiry view")
    parser.add_argument("tickers", nargs="*", type=str.upper)
    args = parser.parse_intermixed_args()
    if not 1 <= args.start_year <= year:
        parser.error(f"--start-year must be between 1 and {year}")
    if args.by_expire and args.tickers:
        parser.error("--by-expire does not accept tickers")

    group = PortfolioGroup()
    if args.by_expire:
        display_by_expire(group)
        return
    if not args.tickers:
        display_total_pnl(group)
        display_open_positions(group)
        display_by_expire(group)
    display_by_stock(group, args.tickers or ALL, year, args.start_year)


if __name__ == "__main__":
    main()
