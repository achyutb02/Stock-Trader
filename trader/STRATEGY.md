# Trading playbook, version 2

Written Nov 9, 2026 after a review of every order since Oct 27. The rules in
`trader/config.json` are enforced by `trader-risk/check.py`; the rest is the
routine every report follows. Orders follow the autopilot section below.

## What the review found

Every single option placed directly filled within minutes. Every two-leg
spread typed into the app by hand, and bid under the middle of a wide market,
never filled, and the idea then moved without us. Saving a few cents on the
entry cost several times that in missed profit.

Weak points, biggest first:

1. **Bids under the middle of a wide market.** A spread quoted $0.24 / $0.43 is 57% wide. A bid below the middle of a market like that does not fill.
2. **A structure that cannot be placed directly.** Spreads have to be typed into the app by hand; every winner was a single option placed in seconds.
3. **Stale prices.** Prices proposed at 5:43 am MT come from the previous close. By the open they were wrong.
4. **Buying while the stock was still falling.** An entry at RSI 25 fell another 22% in option terms before it turned.
5. **Exits made up as we went.** No fixed rule for moving a stop up as a trade worked.
6. **Idle cash.** Because of 1 to 3, most of the account sat unused for days.

## Entry

1. **Single options first.** Calls or puts with a premium of $0.40 or less (max loss $40), placed directly. A two-leg spread only when no single option passes, priced at the middle plus $0.02, one attempt.
2. **Liquid only** (checked by `check.py`, numbers go on the order as `"quote"`):
   - bid/ask no wider than 15% of the middle
   - open interest 500 or more
   - delta between 0.25 and 0.60
   - 21 or more days to expiry, and no earnings before expiry
3. **The turn is confirmed.** For calls: RSI was under 35 in the last 5 sessions and is rising, and the price is above yesterday's high or its 5-day average. For puts: RSI over 70 and falling, price below yesterday's low or its 5-day average. No buying a stock that is still falling.
4. **Priced to fill.** Limit = the middle plus 1 or 2 cents (the broker's high-fill price). The proposal states a max price; the yes covers one re-price up to that max 15 minutes later. Never bid under the middle.
5. **Live prices only.** Firm prices come after 9:45 am ET from live quotes. Before the open the report gives a ready list: up to 3 candidates, each with its trigger and max price (`trader/ready.json`).
6. **Two strikes.** An idea that missed twice is dropped for the week.
7. **Pullback re-entry (owner, Dec 20, 2026).** If a ready-list stock gaps up past its trigger at the open (too far above its max price to buy, as OSCR and IREN did), it is not dropped. If it comes back to within 1% of its trigger later that same day, before 3:30 pm ET, buy it then, as long as every other rule still passes at that moment (turn still confirmed, live quote inside the liquidity gates, option premium $0.40 or less, within the day's new-position limit). The stop and the exit ladder are set from the actual fill. If it does not come back that day, the idea moves to the next day's ready list only if it still meets the turn rule. The $0.40 premium cap stays (owner, Dec 20, 2026).

## Exit ladder

| When the option is | Do |
| --- | --- |
| Just bought | GTC stop-limit at 50% of the premium paid, limit 2 to 3 cents under |
| Up 40% | Raise the stop to the entry price |
| Up 70% | Raise the stop to lock in +35% |
| Up 100%, or the stock hits its target | Sell |
| Not up 20% after 10 trading days, or 21 days from expiry | Close |

A stop is never lowered.

**Gap rule (added Nov 10, 2026).** A stop-limit cannot protect against an
overnight gap: if the option opens below the stop's limit price, the sell
order just sits above the market. Treat the stop as hit. At the first check
after the open, cancel the stop, confirm it is cancelled, and sell at the
middle. Do not wait for a bounce, and do not replace it with a lower stop.
Because a gap can skip any stop, size every bet so that losing all of it is
acceptable.

## Risk

- Each bet can lose at most $40. All open options together stay at or under 50% of the account.
- No two bets on the same theme.
- After two losing trades in a row, the next bet is $25 or less until a win.
- Max order $110. No margin, no short sales.

## Shares route (added Nov 12, 2026)

Most turn setups fail on the option rules (wide markets, thin open interest,
premium over $0.40), so cash sat idle (about 79% of the account). Whole shares
are already allowed under autopilot and have no spread or open-interest
problem. A turn that passes the Entry rule 3 but has no option that passes the
gates may be bought as whole shares instead:

- Same turn rule (RSI was under 35 in the last 5 sessions and is rising, price above yesterday's high or its 5-day average; mirror for shorts is not allowed, so no shares on the put side).
- Stock $5 to $35, market cap over $5B, no earnings before the planned exit.
- Size: at most 50% of the account in the shares, max order $110, loss to the stop at most $40 (in practice the stop is about 5% under the entry).
- GTC stop-limit placed right after the fill, about 5% under the fill, limit 10 cents under. Stops only move up.
- Exit: at +10% raise the stop to the entry price; at +20% sell; if not up 5% after 10 trading days, sell.
- Gap rule applies: if the stock opens under the stop's limit, sell at the first check.
- Overseas-news stocks (ADRs of Brazil, China, Taiwan firms) keep the same size cap; the gap risk is accepted because the loss is small.

## Scorecard

Every Friday evening: closed trades, win rate, average win against average
loss, and fills missed. The plan is working when the average win is at least
1.5 times the average loss. A handful of closed trades is too few to prove
an edge; the scorecard is how we find out.

## Autopilot (standing permission from the owner, Nov 9, 2026)

The owner is not always online and gave standing permission to enter and exit
trades without asking each time. The agent acts on its own only inside these
limits, and reports every action as soon as it is done:

- Only trades that follow this playbook and PASS `trader-risk/check.py`.
- Single-leg options or whole shares only. Two-leg spreads cannot be placed by the agent, so they are proposed, never auto-entered.
- At most 2 new positions a day, at most $40 at risk on each new option, all options at or under 50% of the account, max order $110.
- Every buy gets its GTC stop right after the fill. Stops follow the exit ladder and are only ever raised.
- Pause rule: if the account is down 10% in a day, no new entries for the rest of that day. If it is 15% or more below its high, no new entries that day, and every later new bet is $25 or less until the account is back above that line. Exits and stop raises always continue.
- **Option exception (owner, Nov 29, 2026: "Raise"):** while the account is under the pause line, a single-leg option may cost up to $40 at risk (premium $0.40 or less), under these guardrails: only one option open at a time; the turn is confirmed and every liquidity gate passes; the 50% premium stop goes in right after the fill; shares stay at $25 or less. One losing option sends options back to $25 until the next winning trade. The down-10%-in-a-day pause still blocks all entries.
- **Options at full size (owner, Dec 17, 2026: one-share bets "aren't doing anything", chose "Lift cap to $40 options"):** the $25 pause cap no longer applies to options. Each new single-leg option may risk up to $40 (premium $0.40 or less) with every normal gate (turn confirmed, liquidity, delta 0.25-0.60, 21+ days, no earnings before expiry), the 50% premium stop right after the fill, and all options at or under 50% of the account. The "one losing option sends options back to $25" fallback above is dropped. Options are now the preferred route for new bets; shares stay at $25 or less while the account is under the 15% line. The down-10%-in-a-day pause and the two-losses-in-a-row $25 rule still apply.
- Never ask the owner (owner, Nov 10, 2026: "You are in autopilot, don't ask me"). Decide and act inside these limits, then report what was done.
- No margin, no short sales, no money moved in or out.
- The owner can end autopilot at any time by saying "stop autopilot".
