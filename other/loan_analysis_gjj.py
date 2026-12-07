from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import unicodedata

TOTAL_AMOUNT = Decimal("1000000.00")
MONTHS = 240
FIRST_MONTH = date(2024, 2, 1)
PAYMENT_DAY = 20
AS_OF = date(2026, 12, 6)
CENT = Decimal("0.01")

# Rates start with the listed installment; transition dates are unconfirmed.
RATES = (
    (1, Decimal("0.031")),
    (12, Decimal("0.0285")),
    (24, Decimal("0.026")),
)
INTEREST_OVERRIDES = {
    1: Decimal("2238.89"),
    12: Decimal("2339.03"),
    24: Decimal("2028.10"),
}


def _rate_for_period(period):
    rate = RATES[0][1]
    for start, new_rate in RATES:
        if start > period:
            break
        if period == start and period != 1:
            old = format((rate * 100).normalize(), "f")
            new = format((new_rate * 100).normalize(), "f")
            return f"{old}% → {new}% 过渡", new_rate
        rate = new_rate
    return f"{format((rate * 100).normalize(), 'f')}%", rate


def build_schedule(as_of=AS_OF):
    principal = (TOTAL_AMOUNT / MONTHS).quantize(CENT, rounding=ROUND_HALF_UP)
    balance = TOTAL_AMOUNT
    rows = []
    for i in range(MONTHS):
        month = FIRST_MONTH.month - 1 + i
        due = date(FIRST_MONTH.year + month // 12, month % 12 + 1, PAYMENT_DAY)
        if due > as_of or balance == 0:
            break
        period = i + 1
        label, rate = _rate_for_period(period)

        interest = INTEREST_OVERRIDES.get(period, balance * rate / 12)
        interest = interest.quantize(CENT, rounding=ROUND_HALF_UP)
        amount = min(principal, balance)
        balance -= amount
        rows.append({
            "period": period,
            "date": due,
            "principal": amount,
            "interest": interest,
            "rate": label,
            "balance": balance,
        })
    return rows


def _print_table(rows):
    table = [("期数", "月份／日期", "还本金额", "利息（元）", "年利率口径", "剩余本金")]
    for row in rows:
        table.append((
            str(row["period"]), row["date"].strftime("%Y-%m"),
            f"{row['principal']:,.2f}", f"{row['interest']:,.2f}",
            row["rate"], f"{row['balance']:,.2f}",
        ))

    widths = [0] * len(table[0])
    for row in table:
        for i, cell in enumerate(row):
            width = 0
            for char in cell:
                width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
            widths[i] = max(widths[i], width)

    print(f"公积金贷款还款明细，截至 {AS_OF.isoformat()}（金额单位：元）\n")
    for row in table:
        cells = []
        for i, cell in enumerate(row):
            width = 0
            for char in cell:
                width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
            cells.append(cell + " " * (widths[i] - width))
        print("| " + " | ".join(cells) + " |")


def _print_summary(rows):
    principal = Decimal("0")
    interest = Decimal("0")
    for row in rows:
        principal += row["principal"]
        interest += row["interest"]
    balance = rows[-1]["balance"] if rows else TOTAL_AMOUNT
    print(f"\n汇总截至 {AS_OF.isoformat()}：")
    print(f"正常归还本金：{principal:,.2f} 元")
    print("提前归还本金：0.00 元")
    print(f"{len(rows)} 期月供利息合计：{interest:,.2f} 元")
    print(f"剩余本金：{balance:,.2f} 元")
    print("\n首期及调息过渡期采用实付利息，不反推具体调息日期。")
    print("无提前还款；未到期利息不计入汇总。")


def main():
    rows = build_schedule()
    _print_table(rows)
    _print_summary(rows)


if __name__ == "__main__":
    main()
