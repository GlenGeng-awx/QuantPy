from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


def display_total_pnl(portfolio_group):
    for portfolio in portfolio_group.portfolios:
        print(f"\n===== {portfolio.currency} =====")
        display_pnl(portfolio.positions.values())


def display_open_positions(portfolio_group):
    for portfolio in portfolio_group.portfolios:
        print(f"\n---------------------\nOpen Positions ({portfolio.currency})\n---------------------")
        for stock_name in sorted(portfolio.positions):
            position = portfolio.positions[stock_name]
            if not position.is_open:
                continue

            print(f"\n{stock_name}:")
            stock = position.stock
            if stock.num > 0:
                shares = f"{stock.num:,} shares"
                close = f"close={_format_amount(stock.close_price)}"
                cost = f"cost={_format_amount(stock.cost)}"
                adjusted_cost = _format_amount(position.cost_with_options)
                realized_pnl, unrealized_pnl = stock.pnl
                realized_text = f"realized={_format_amount(realized_pnl)}"

                col1_width = max(len(shares), len(close))
                col2_width = max(len(cost), len(realized_text))

                print(f"\t{shares:<{col1_width}}  {cost:<{col2_width}}  "
                      f"cost(w/ options)={adjusted_cost}")
                print(f"\t{close:<{col1_width}}  {realized_text:<{col2_width}}  "
                      f"unrealized={_format_amount(unrealized_pnl)}\n")

            options = []
            for option in position.options:
                if not option.closed:
                    options.append(option)
            lines = []
            for option in sorted(options, key=lambda option: option.expire):
                realized_pnl, open_premium = option.pnl
                strike = _format_amount(option.strike)
                lines.append(f"{option.strategy:<12} {option.expire} {strike:>7} x{option.num}  "
                             f"realized={_format_amount(realized_pnl):>8}  "
                             f"unrealized={_format_amount(open_premium):>8}")
            if lines:
                print("\t" + "-" * max(map(len, lines)))
            for line in lines:
                print("\t" + line)


def display_by_expire(portfolio_group):
    today = date.today()
    current_date = today.isoformat()
    cutoff = (today - timedelta(weeks=2)).isoformat()

    for portfolio in portfolio_group.portfolios:
        print(f"\n---------------------\nBy Expire ({portfolio.currency})\n---------------------")
        options_by_expiry = {}
        for position in portfolio.positions.values():
            for option in position.options:
                if option.expire >= cutoff:
                    options_by_expiry.setdefault(option.expire, []).append(option)

        qty_width = max(
            (len(str(option.num)) for options in options_by_expiry.values() for option in options),
            default=1,
        )
        for expiry, options in sorted(options_by_expiry.items()):
            prefix = "-" if expiry < current_date else "+"
            print(f"\n{prefix} {expiry}:")

            total_realized = total_open_premium = total_fees = 0
            width = 0
            for option in sorted(options, key=lambda option: option.stock_name):
                realized_pnl, open_premium = option.pnl

                total_realized += realized_pnl
                total_open_premium += open_premium
                total_fees += option.total_fees

                flag = "*" if not option.closed else " "
                line = (f"{option.stock_name:<5} {option.strategy:<12} {option.expire} "
                        f"{option.strike:>7} x{option.num:<{qty_width}}  "
                        f"realized={realized_pnl:>8.2f}  unrealized={open_premium:>8.2f}")
                print(f"\t{flag} {line}")
                width = max(width, len(line))

            subtotal = (f"Subtotal: realized= {total_realized:.2f}, "
                        f"unrealized= {total_open_premium:.2f}, fees= {total_fees:.2f}")
            print("\t  " + "-" * max(width, len(subtotal)))
            print(f"\t  {subtotal}")


def display_by_stock(portfolio_group, stock_names, year, start_year):
    for portfolio in portfolio_group.portfolios:
        if not any(stock_name in portfolio.positions for stock_name in stock_names):
            continue
        print(f"\n---------------------\nBy Stock ({portfolio.currency})\n---------------------")
        for stock_name in stock_names:
            if stock_name in portfolio.positions:
                display_position(portfolio.positions[stock_name], portfolio.currency,
                                 year, start_year)


def display_position(position, currency, year, start_year):
    print(f"\n{position.stock_name}:")
    display_pnl((position,))

    stock = position.stock
    if stock.num > 0:
        print()
        print(f"\t{stock.num:,} shares  Net stock outlay/share: {stock.cost:.3f}"
              f"  After realized option P&L/share: {position.cost_with_options:.3f}")

    display_stock_lots(stock, currency, year, start_year)
    display_options(position.options, year, start_year)


def display_pnl(positions):
    stock_realized = stock_unrealized = stock_fees = 0.0
    option_realized = open_premium = option_fees = 0.0

    for position in positions:
        stock, options = position.stock, position.options

        realized_pnl, unrealized_pnl = stock.pnl
        stock_realized += realized_pnl
        stock_unrealized += unrealized_pnl
        stock_fees += stock.total_fees

        option_realized += options.realized_pnl
        open_premium += options.open_premium
        option_fees += options.total_fees

    print("\tAll-time P&L & Fees")
    header = f"{'Activity':<8}  {'Realized gross':>14}  {'Fees':>10}"
    print("\t" + "-" * len(header))
    print("\t" + header)

    for label, realized_pnl, fees in (
            ("Stock", stock_realized, stock_fees),
            ("Option", option_realized, option_fees),
            ("Total", stock_realized + option_realized, stock_fees + option_fees),
    ):
        line = f"{label:<8}  {realized_pnl:>14,.2f}  {fees:>10,.2f}"
        if label == "Total":
            print("\t" + "-" * len(line))
        print("\t" + line)
    print()
    print(f"\t{'Stock unrealized':<19}  {stock_unrealized:>15,.2f}")
    print(f"\t{'Open option premium':<19}  {open_premium:>15,.2f}")


def display_stock_lots(stock, currency, year, start_year):
    lots = stock.lots
    if not lots:
        return
    mark = stock.close_price
    print("\n\t--- Stock FIFO Lots ---")
    print(f"\t{currency}, gross | Mark {mark:.3f} ({stock.close_date})")
    print("\t- Sold out | > Current FIFO lot | + Not yet sold | Sold = cumulative\n")

    lot_rows = []
    total_bought = total_sold = total_open = 0
    total_unrealized = 0.0
    total_realized_by_year = {}
    found_first_open_lot = False
    for lot_id, lot in enumerate(lots, 1):
        buy_entry = lot.buy_entry
        remaining = lot.remaining
        sold = buy_entry.num - remaining
        realized_by_year = {}
        for sale_match in lot.sale_matches:
            sale_year = int(sale_match.sell_entry.date[:4])
            if start_year <= sale_year <= year:
                total_realized_by_year[sale_year] = (
                        total_realized_by_year.get(sale_year, 0.0) + sale_match.realized
                )
                realized_by_year[sale_year] = (
                        realized_by_year.get(sale_year, 0.0) + sale_match.realized
                )

        unrealized_pnl = (mark - buy_entry.price) * remaining if remaining else 0.0
        status = "+" if remaining else "-"
        if remaining and not found_first_open_lot:
            status = ">"
            found_first_open_lot = True
        label = f"{status} L{lot_id:02d}"
        lot_rows.append((label, buy_entry, sold, remaining, realized_by_year, unrealized_pnl))
        total_bought += buy_entry.num
        total_sold += sold
        total_open += remaining
        total_unrealized += unrealized_pnl

    sale_years = sorted(total_realized_by_year)
    print_rows = [("  Lot", "Buy Date", "Buy Px", "Bought", "Sold", "Open",
                   *(f"Realized {sale_year}" for sale_year in sale_years), "Unrealized")]
    for label, buy_entry, sold, remaining, realized_by_year, unrealized_pnl in lot_rows:
        realized_cells = []
        for sale_year in sale_years:
            if sale_year in realized_by_year:
                realized_cells.append(_format_amount(realized_by_year[sale_year], places=2))
            else:
                realized_cells.append("")
        print_rows.append((label, buy_entry.date, f"{buy_entry.price:,.3f}", f"{buy_entry.num:,}",
                           f"{sold:,}", f"{remaining:,}", *realized_cells,
                           _format_amount(unrealized_pnl, places=2)))
    total_realized_cells = []
    for sale_year in sale_years:
        total_realized_cells.append(_format_amount(total_realized_by_year[sale_year], places=2))
    print_rows.append(("Total", "", "", f"{total_bought:,}", f"{total_sold:,}",
                       f"{total_open:,}", *total_realized_cells,
                       _format_amount(total_unrealized, places=2)))

    widths = [0] * len(print_rows[0])
    for row in print_rows:
        for column, cell in enumerate(row):
            widths[column] = max(widths[column], len(cell))

    previous_buy_year = None
    for row_index, row in enumerate(print_rows):
        cells = []
        for column, cell in enumerate(row):
            width = widths[column]
            cells.append(cell.ljust(width) if column < 2 else cell.rjust(width))
        line = "  ".join(cells)

        if row[0] == "Total":
            print("\t" + "-" * len(line))
        elif row_index > 0:
            buy_year = row[1][:4]
            if previous_buy_year is not None and buy_year != previous_buy_year:
                print("\t" + f" {buy_year} buys ".center(len(line), "-"))
            previous_buy_year = buy_year
        print("\t" + line)

    printed_sales = False
    for lot_id, lot in enumerate(lots, 1):
        sale_matches = []
        for sale_match in lot.sale_matches:
            sale_year = int(sale_match.sell_entry.date[:4])
            if start_year <= sale_year <= year:
                sale_matches.append(sale_match)
        if not sale_matches:
            continue
        if not printed_sales:
            print("\n\t\t--- Stock FIFO Sales ---")
            printed_sales = True
        buy_entry = lot.buy_entry
        print(f"\n\t\tL{lot_id:02d}  BUY  {buy_entry.date}  "
              f"{buy_entry.num:,} @ {buy_entry.price:,.3f}")
        for sale_id, sell_entry, matched_qty, realized_pnl in sale_matches:
            print(f"\t\t     SELL {sell_entry.date}  S{sale_id:02d}  "
                  f"{matched_qty:,} @ {sell_entry.price:,.3f}  realized={realized_pnl:+,.3f}")


def display_options(options, year, start_year):
    rows_by_contract = {}
    realized_by_year = {}
    total_open_premium = 0.0

    for option in options:
        contract_key = (option.expire, option.strategy, option.strike)
        open_dates = []

        for lot in option.lots:
            open_date = lot.open_entry.date
            if lot.remaining:
                open_dates.append(open_date)

            for close_match in lot.close_matches:
                exit_date = close_match.close_entry.date
                exit_year = int(exit_date[:4])
                if start_year <= exit_year <= year:
                    rows_by_contract.setdefault(contract_key, []).append(
                        (exit_date, open_date, close_match.qty, close_match.realized)
                    )
                    realized_by_year[exit_year] = (
                            realized_by_year.get(exit_year, 0.0) + close_match.realized
                    )

        if option.closed:
            continue

        first_open, last_open = min(open_dates), max(open_dates)
        open_date = first_open if first_open == last_open else f"{first_open}..{last_open}"

        _, open_premium = option.pnl
        rows_by_contract.setdefault(contract_key, []).append(("", open_date, option.num, open_premium))
        total_open_premium += open_premium

    if not rows_by_contract:
        return

    years = sorted(realized_by_year)
    table = [("", "Expiry", "Strategy", "Strike", "Qty", "Open Date", "Exit Date",
              *(f"Realized {y}" for y in years), "Entry Premium")]
    for (expiry, strategy, strike), rows in sorted(rows_by_contract.items()):
        rows.sort(key=lambda row: (not row[0], row[0]))
        for exit_date, open_date, qty, amount in rows:
            exit_year = int(exit_date[:4]) if exit_date else None
            table.append(("-" if exit_date else "+", expiry, strategy, str(strike),
                          f"{qty:,}", open_date, exit_date,
                          *(f"{amount:,.2f}" if y == exit_year else "" for y in years),
                          "" if exit_date else f"{amount:,.2f}"))
    table.append(("", "Total", "", "", "", "", "",
                  *(f"{realized_by_year[y]:,.2f}" for y in years), f"{total_open_premium:,.2f}"))

    print("\n\t--- Options ---")
    print("\t- Settled | + Open\n")

    widths = [0] * len(table[0])
    for row in table:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    for row in table:
        cells = []
        for i, cell in enumerate(row):
            cells.append(cell.rjust(widths[i]) if i in (3, 4) or i >= 7 else cell.ljust(widths[i]))
        line = cells[0] + " " + "  ".join(cells[1:])
        if row[1] == "Total":
            print("\t" + "-" * len(line))
        print("\t" + line.rstrip())
    print()


def _format_amount(value, places=3):
    precision = Decimal(1).scaleb(-places)
    rounded = Decimal(str(value)).quantize(precision, rounding=ROUND_HALF_UP)
    text = f"{rounded:,f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text
