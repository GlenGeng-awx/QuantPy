# 夫妻还贷资金记录（截至 2026-12-06，单位：元）
#
# 首期现金（2024-02）：首月不能用公积金冲还贷，我和老婆各转入
# 16,750.00，合计 33,500.00。账户扣首期公积金贷款和商贷本息
# 共 33,416.98，另扣办卡工本费 5.00，剩余 78.02。
#
# 公积金累计实际出金（不含首期现金和提前还款）：
#   我：主账号 565,503.00，补充公积金 144,105.62。
#   老婆：公积金账号 318,906.57。
#   合计 1,028,515.19，与两笔贷款第 2 至 34 期本息一致。
#
# 商贷提前还款（仅本金）：
#   2025-12-12：我 530,000.00，老婆 270,000.00，合计 800,000.00。
#   2026-07-02：我 250,000.00，老婆 250,000.00，合计 500,000.00。
#   2026-12-03：我 660,000.00，老婆 140,000.00，合计 800,000.00。
#
# 更新时：用同一截止日的公积金扣款和贷款流水重新对账。
# 分开记录首期现金、公积金出金和提前还款；工本费和账户余款

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import unicodedata

TOTAL_AMOUNT = Decimal("3730000.00")
MONTHS = 240
FIRST_MONTH = date(2024, 2, 1)
PAYMENT_DAY = 21
AS_OF = date(2026, 12, 6)
CENT = Decimal("0.01")

# Rates start with the listed installment; transition dates are unconfirmed.
RATES = (
    (1, Decimal("0.041")),
    (10, Decimal("0.039")),
    (13, Decimal("0.033")),
    (19, Decimal("0.032")),
)
INTEREST_OVERRIDES = {
    1: Decimal("11469.75"),
    10: Decimal("11767.63"),
    13: Decimal("9980.86"),
    19: Decimal("9239.00"),
}
PREPAYMENTS = (
    (date(2025, 12, 12), Decimal("800000.00")),
    (date(2026, 7, 2), Decimal("500000.00")),
    (date(2026, 12, 3), Decimal("800000.00")),
)


def _rate_for_period(period):
    rate = RATES[0][1]
    for start, new_rate in RATES:
        if start > period:
            break
        if period == start and period != 1:
            return f"{rate * 100:.1f}% → {new_rate * 100:.1f}% 过渡", new_rate
        rate = new_rate
    return f"{rate * 100:.1f}%", rate


def build_schedule(as_of=AS_OF):
    regular_principal = (TOTAL_AMOUNT / MONTHS).quantize(CENT, rounding=ROUND_HALF_UP)

    rows = []
    for i in range(MONTHS):
        month = FIRST_MONTH.month - 1 + i
        due = date(FIRST_MONTH.year + month // 12, month % 12 + 1, PAYMENT_DAY)
        if due > as_of:
            break
        rows.append({
            "period": i + 1,
            "date": due,
            "principal": regular_principal,
            "interest": None,
            "rate": None,
            "balance": None,
        })
    for when, prepaid_principal in PREPAYMENTS:
        if when <= as_of:
            rows.append({
                "period": None,
                "date": when,
                "principal": prepaid_principal,
                "interest": None,
                "rate": None,
                "balance": None,
            })
    # On the same day, apply prepayments before the scheduled installment.
    rows.sort(key=lambda row: (row["date"], row["period"] is not None, row["principal"]))

    balance = TOTAL_AMOUNT
    pending = []
    for i, row in enumerate(rows):
        if balance == 0:
            return rows[:i]
        when = row["date"]
        period = row["period"]
        principal = row["principal"]
        if period is None:
            if principal <= 0 or principal > balance:
                raise ValueError("Prepayment must be positive and within the balance")
            pending.append((when, principal))
        else:
            label, rate = _rate_for_period(period)
            balance_before_prepayments = balance
            for _, paid in pending:
                balance_before_prepayments += paid
            interest = balance_before_prepayments * rate / 12
            for paid_at, paid in pending:
                # Prepayments reduce interest from the following day.
                days = max((when - paid_at).days - 1, 0)
                interest -= paid * rate / 360 * days
            interest = INTEREST_OVERRIDES.get(period, interest)
            row["interest"] = interest.quantize(CENT, rounding=ROUND_HALF_UP)
            row["rate"] = label
            pending.clear()
            principal = min(principal, balance)
        balance -= principal
        row["principal"] = principal
        row["balance"] = balance
    return rows


def _print_table(rows):
    table = [("期数", "月份／日期", "还本金额", "利息（元）", "年利率口径", "剩余本金")]
    extra = 0
    for row in rows:
        if row["period"] is None:
            extra += 1
            number = f"提前还{extra}"
            when = row["date"].isoformat()
            paid_interest = ""
            rate = ""
        else:
            number = str(row["period"])
            when = row["date"].strftime("%Y-%m")
            paid_interest = f"{row['interest']:,.2f}"
            rate = row["rate"]
        table.append((
            number, when, f"{row['principal']:,.2f}", paid_interest,
            rate, f"{row['balance']:,.2f}",
        ))

    widths = [0] * len(table[0])
    for row in table:
        for i, cell in enumerate(row):
            width = 0
            for char in cell:
                width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
            widths[i] = max(widths[i], width)

    print(f"贷款还款明细，截至 {AS_OF.isoformat()}（金额单位：元）\n")
    for row in table:
        cells = []
        for i, cell in enumerate(row):
            width = 0
            for char in cell:
                width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
            cells.append(cell + " " * (widths[i] - width))
        print("| " + " | ".join(cells) + " |")


def _print_summary(rows):
    prepaid = Decimal("0")
    regular = Decimal("0")
    interest = Decimal("0")
    count = 0
    for row in rows:
        if row["period"] is None:
            prepaid += row["principal"]
        else:
            regular += row["principal"]
            interest += row["interest"]
            count += 1
    balance = rows[-1]["balance"] if rows else TOTAL_AMOUNT
    print(f"\n汇总截至 {AS_OF.isoformat()}：")
    print(f"正常归还本金：{regular:,.2f} 元")
    print(f"提前归还本金：{prepaid:,.2f} 元")
    print(f"{count} 期月供利息合计：{interest:,.2f} 元")
    print(f"剩余本金：{balance:,.2f} 元")
    print("\n首期及调息过渡期采用实付利息，不反推具体调息日期。")
    print("提前还款行仅列本金，利息计入对应月供；未到期利息不计入汇总。")


def main():
    rows = build_schedule()
    _print_table(rows)
    _print_summary(rows)


if __name__ == "__main__":
    main()
