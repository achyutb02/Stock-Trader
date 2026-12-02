---
name: trader-options
description: Options Picker. Takes a dumped option chain (bid, ask, open interest, delta, expiry) and your trader config, drops every contract that fails your gates (days to expiry, bid/ask spread, open interest, delta range, premium cap, earnings before expiry), prints PASS or FAIL with the reason for each, and ranks what is left. Proposes only: with --propose it writes the top pick to trader/orders.json so /trader-risk can check it. Places nothing. Use when the user says "pick an option", "which call", "which put", "scan the chain", "is there a cheap option on this", or before buying any single-leg option.
argument-hint: <chain.json> [--propose] [--max-premium 0.40]
---

# Options Picker

Not financial advice. Options can lose 100% of what you pay. This skill filters and ranks; it never places an order. Any order it proposes still goes through `/trader-risk` and needs your yes before `/trader-broker`.

## How to run it

1. Pull the chain from your broker connector (chain, then instruments for the expiry and type, then quotes) and save it as a chain file:

```
{"symbol": "VOD", "side": "call", "spot": 14.04, "earnings": "2027-02-10",
 "contracts": [{"id": "...", "strike": 14, "expiry": "2027-01-15",
                "bid": 0.50, "ask": 0.60, "open_interest": 1192, "delta": 0.55}]}
```

2. Run it:

```
python3 ${CLAUDE_SKILL_DIR}/options.py chain.json
python3 ${CLAUDE_SKILL_DIR}/options.py chain.json --propose
```

3. Read the table. Every FAIL says why. If nothing passes, do not trade options on that stock.
4. With `--propose`, run `/trader-risk` on the order it wrote.

## What it reads and writes

| file | use |
| --- | --- |
| chain file (argument) | live quotes you dumped from the broker |
| `trader/config.json` | the gates below |
| `trader/orders.json` | written only with `--propose`, one buy order at the middle plus 1 cent, with the quote attached |

## The gates

| gate | config key |
| --- | --- |
| days to expiry at least | `option_min_days_to_expiry` |
| bid/ask spread at most this % of the middle | `option_max_spread_pct` |
| open interest at least | `option_min_open_interest` |
| delta between | `option_delta_min` and `option_delta_max` |
| price near the middle plus 1 cent, at most | `--max-premium`, else `max_option_usd` / 100 |
| no earnings report before expiry | `earnings` in the chain file |

A gate with no config key is off. A contract with a missing number fails, it is never guessed.

## Ranking

Passing contracts sort by tightest spread, then delta nearest 0.40, then deepest open interest.

## Safety

The picker is a filter, not a decision. After the fill, the stop rules in your playbook still apply, and the risk check can still block the order.

## Worked example

A $7 call on a $6.70 stock, quoted bid 0.30 and ask 0.34 with 900 open interest and delta 0.40:

- The middle is 0.32. The spread is 0.04 / 0.32 = 12.5%, inside a 15% limit.
- Open interest 900 is over 500. Delta 0.40 sits inside 0.25 to 0.60.
- The buy price is the middle plus 1 cent, 0.33, which is $33 for one contract and inside a $40 cap.
- It passes. With `--propose` it writes a limit buy at 0.33 for `/trader-risk` to check.

A $14 call quoted bid 0.50 and ask 0.60 fails twice over: the buy price near 0.56 is over a 0.40 cap, and a 0.10 spread on a 0.55 middle is 18%.

## What it does not do

- It does not fetch quotes. You dump them from the broker connector first.
- It does not size the trade beyond one contract. Sizing is the budget and risk skills.
- It does not place stops. Your playbook sets the 50% premium stop right after the fill.
