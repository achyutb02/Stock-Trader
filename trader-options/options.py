#!/usr/bin/env python3
"""trader-options: filter an option chain through your entry gates and rank what is left.

Reads a chain file (the live quotes, dumped from your broker connector) and
trader/config.json. Drops every contract that fails a gate, prints PASS or
FAIL with the reasons, ranks the passes, and with --propose writes the best
one to trader/orders.json as a PROPOSAL for /trader-risk. Places nothing.

Chain file shape:
  {"symbol": "VOD", "side": "call", "spot": 14.04, "earnings": "2027-02-10",
   "contracts": [{"id": "...", "strike": 14, "expiry": "2027-01-15",
                  "bid": 0.5, "ask": 0.6, "open_interest": 1192, "delta": 0.55}]}
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CFG = os.path.join(os.path.dirname(HERE), "trader", "config.json")
DEFAULT_ORDERS = os.path.join(os.path.dirname(HERE), "trader", "orders.json")


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def occ_symbol(symbol, expiry, side, strike):
    d = datetime.date.fromisoformat(expiry)
    return "%s%s%s%08d" % (symbol.upper(), d.strftime("%y%m%d"),
                           "C" if side == "call" else "P", int(round(float(strike) * 1000)))


def evaluate(c, side, cfg, today, earnings=None, max_premium=None):
    """Return (reasons it fails, details). Each gate is off if its config key is missing."""
    why = []
    bid, ask = num(c.get("bid")), num(c.get("ask"))
    oi, delta = num(c.get("open_interest")), num(c.get("delta"))
    two_sided = bid is not None and ask is not None and 0 <= bid <= ask and ask > 0
    mid = (bid + ask) / 2.0 if two_sided else None
    spread = 100.0 * (ask - bid) / mid if two_sided and mid else None
    try:
        exp = datetime.date.fromisoformat(c["expiry"])
        days = (exp - today).days
    except (KeyError, ValueError):
        exp, days = None, None

    if days is None:
        why.append("expiry: missing or unreadable")
    elif cfg.get("option_min_days_to_expiry") is not None and days < int(cfg["option_min_days_to_expiry"]):
        why.append("expiry: %d days, under your %d-day minimum" % (days, int(cfg["option_min_days_to_expiry"])))
    if earnings and exp and earnings <= exp:
        why.append("earnings: report on %s lands before expiry" % earnings.isoformat())
    if not two_sided:
        why.append("quote: no two-sided bid/ask")
    elif cfg.get("option_max_spread_pct") is not None and spread > float(cfg["option_max_spread_pct"]) + 1e-9:
        why.append("spread: %.1f%% of the middle, over your %s%% limit" % (spread, cfg["option_max_spread_pct"]))
    if cfg.get("option_min_open_interest") is not None:
        if oi is None:
            why.append("liquidity: open interest missing")
        elif oi < float(cfg["option_min_open_interest"]):
            why.append("liquidity: open interest %d, under %d" % (oi, int(cfg["option_min_open_interest"])))
    lo, hi = cfg.get("option_delta_min"), cfg.get("option_delta_max")
    if lo is not None or hi is not None:
        if delta is None:
            why.append("odds: delta missing")
        else:
            d = abs(delta)
            if lo is not None and d < float(lo) - 1e-9:
                why.append("odds: delta %.2f, under %.2f (a long shot)" % (d, float(lo)))
            if hi is not None and d > float(hi) + 1e-9:
                why.append("odds: delta %.2f, over %.2f" % (d, float(hi)))
    if side == "call" and delta is not None and delta < 0:
        why.append("side: negative delta on a call")
    if side == "put" and delta is not None and delta > 0:
        why.append("side: positive delta on a put")
    cap = max_premium if max_premium is not None else (
        float(cfg["max_option_usd"]) / 100.0 if cfg.get("max_option_usd") else None)
    if cap is not None and mid is not None:
        buy = round(mid + 0.01, 2)
        if buy > cap + 1e-9:
            why.append("price: buying near $%.2f, over your $%.2f premium cap" % (buy, cap))
    return why, {"mid": mid, "spread": spread, "oi": oi, "delta": delta, "days": days}


def rank_key(row):
    d = row["d"]
    return (round(d["spread"], 1), abs(abs(d["delta"]) - 0.40), -d["oi"])


def run(chain, cfg, today, max_premium=None):
    side = chain.get("side", "call")
    earn = None
    if chain.get("earnings"):
        earn = datetime.date.fromisoformat(chain["earnings"])
    rows = []
    for c in chain.get("contracts", []):
        why, d = evaluate(c, side, cfg, today, earn, max_premium)
        rows.append({"c": c, "why": why, "d": d})
    passed = sorted([r for r in rows if not r["why"]], key=rank_key)
    failed = [r for r in rows if r["why"]]
    return rows, passed, failed


def propose(chain, best, cfg):
    c, d = best["c"], best["d"]
    side = chain.get("side", "call")
    limit = round(d["mid"] + 0.01, 2)
    return {"symbol": occ_symbol(chain["symbol"], c["expiry"], side, c["strike"]),
            "side": "buy", "qty": "1", "type": "limit", "time_in_force": "day",
            "limit_price": "%.2f" % limit,
            "instrument_id": c.get("id"),
            "quote": {"bid": num(c.get("bid")), "ask": num(c.get("ask")),
                      "open_interest": num(c.get("open_interest")), "delta": num(c.get("delta"))}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gate and rank an option chain. Proposes only.")
    ap.add_argument("chain", help="chain JSON file")
    ap.add_argument("--config", default=DEFAULT_CFG)
    ap.add_argument("--today", default=None, help="YYYY-MM-DD (default: today)")
    ap.add_argument("--max-premium", type=float, default=None,
                    help="cap on the price per share (default: max_option_usd / 100)")
    ap.add_argument("--propose", action="store_true",
                    help="write the top pick to the orders file for /trader-risk")
    ap.add_argument("--orders", default=DEFAULT_ORDERS)
    a = ap.parse_args(argv)
    with open(a.chain) as fh:
        chain = json.load(fh)
    with open(a.config) as fh:
        cfg = json.load(fh)
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
    rows, passed, failed = run(chain, cfg, today, a.max_premium)

    print("%s %ss, spot %s, %d contracts" % (chain.get("symbol"), chain.get("side", "call"),
                                           chain.get("spot", "?"), len(rows)))
    for r in rows:
        c, d = r["c"], r["d"]
        tag = "PASS" if not r["why"] else "FAIL"
        mid = "%.2f" % d["mid"] if d["mid"] is not None else "n/a"
        print("  %s  %s $%s  mid %s  delta %s  OI %s" % (
            tag, c.get("expiry"), c.get("strike"), mid,
            "%.2f" % d["delta"] if d["delta"] is not None else "n/a",
            int(d["oi"]) if d["oi"] is not None else "n/a"))
        for w in r["why"]:
            print("        - " + w)
    if not passed:
        print("\nNo contract passes. Do not trade options on this one.")
        return 1
    print("\nRanked (tightest spread, delta nearest 0.40, deepest open interest):")
    for i, r in enumerate(passed, 1):
        c, d = r["c"], r["d"]
        print("  %d. %s $%s  mid %.2f  spread %.1f%%  delta %.2f  OI %d"
              % (i, c["expiry"], c["strike"], d["mid"], d["spread"], abs(d["delta"]), d["oi"]))
    if a.propose:
        order = propose(chain, passed[0], cfg)
        with open(a.orders, "w") as fh:
            json.dump({"orders": [order]}, fh, indent=2)
        print("\nProposed %s at limit %s -> %s. Run /trader-risk next; this skill places nothing."
              % (order["symbol"], order["limit_price"], a.orders))
    return 0


if __name__ == "__main__":
    sys.exit(main())
