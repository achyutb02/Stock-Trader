import datetime
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
import io

from _load import load

opt = load("trader-options", "options")
CFG = {"max_option_usd": 40, "option_min_days_to_expiry": 21, "option_max_spread_pct": 15,
       "option_min_open_interest": 500, "option_delta_min": 0.25, "option_delta_max": 0.6}
TODAY = datetime.date(2026, 12, 2)


def contract(**kw):
    c = {"id": "x", "strike": 7, "expiry": "2027-01-15", "bid": 0.30, "ask": 0.34,
         "open_interest": 900, "delta": 0.40}
    c.update(kw)
    return c


def chain(*cs, **kw):
    d = {"symbol": "SKYD", "side": "call", "spot": 6.7, "contracts": list(cs)}
    d.update(kw)
    return d


class Options(unittest.TestCase):
    def test_good_contract_passes(self):
        _, passed, failed = opt.run(chain(contract()), CFG, TODAY)
        self.assertEqual(len(passed), 1)
        self.assertEqual(failed, [])

    def test_vod_real_quotes_fail(self):
        a = contract(strike=14, bid=0.50, ask=0.60, open_interest=1192, delta=0.5516)
        b = contract(strike=15, bid=0.15, ask=0.20, open_interest=17158, delta=0.255)
        _, passed, failed = opt.run(chain(a, b), CFG, TODAY)
        self.assertEqual(passed, [])
        self.assertTrue(any("premium cap" in w for w in failed[0]["why"]))
        self.assertTrue(any("spread" in w for w in failed[1]["why"]))

    def test_each_gate(self):
        cases = {
            "expiry": contract(expiry="2026-12-10"),
            "open interest": contract(open_interest=100),
            "delta": contract(delta=0.1),
            "spread": contract(bid=0.20, ask=0.34),
        }
        for name, c in cases.items():
            _, passed, failed = opt.run(chain(c), CFG, TODAY)
            self.assertEqual(passed, [], name)

    def test_earnings_before_expiry_fails(self):
        _, passed, _ = opt.run(chain(contract(), earnings="2027-01-05"), CFG, TODAY)
        self.assertEqual(passed, [])

    def test_missing_number_fails(self):
        _, passed, _ = opt.run(chain(contract(delta=None)), CFG, TODAY)
        self.assertEqual(passed, [])

    def test_ranking_prefers_tight_spread(self):
        tight = contract(strike=7, bid=0.30, ask=0.32)
        wide = contract(strike=8, bid=0.30, ask=0.34)
        _, passed, _ = opt.run(chain(wide, tight), CFG, TODAY)
        self.assertEqual(passed[0]["c"]["strike"], 7)

    def test_occ_symbol(self):
        self.assertEqual(opt.occ_symbol("skyd", "2027-01-15", "call", 7), "SKYD270115C00007000")

    def test_propose_writes_order(self):
        with tempfile.TemporaryDirectory() as d:
            cp, cf, op = (os.path.join(d, n) for n in ("chain.json", "cfg.json", "orders.json"))
            with open(cp, "w") as fh:
                json.dump(chain(contract()), fh)
            with open(cf, "w") as fh:
                json.dump(CFG, fh)
            with redirect_stdout(io.StringIO()):
                rc = opt.main([cp, "--config", cf, "--today", "2026-12-02", "--propose", "--orders", op])
            self.assertEqual(rc, 0)
            with open(op) as fh:
                o = json.load(fh)["orders"][0]
            self.assertEqual(o["symbol"], "SKYD270115C00007000")
            self.assertEqual(o["limit_price"], "0.33")
            self.assertEqual(o["quote"]["open_interest"], 900)


if __name__ == "__main__":
    unittest.main()
