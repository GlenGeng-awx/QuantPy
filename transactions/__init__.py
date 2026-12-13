"""Portfolio report usage (run from the repository root).

Full report: P&L by currency, Open Positions, By Expire, then By Stock:
    python3 -m transactions

By Stock for selected tickers:
    python3 -m transactions NVO TTD

Show realized columns and stock sales from 2026 onward:
    python3 -m transactions --start-year 2026 NVO TTD

    The default window is the current calendar year and the previous two.
    All-time P&L is unchanged; FIFO still uses the full transaction history.

Expiry view only (past two weeks and future expiries; no ticker arguments):
    python3 -m transactions --by-expire
"""
