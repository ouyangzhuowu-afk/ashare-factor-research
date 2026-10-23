"""时期隔离与成本账本的手算、边界及集成测试；仅用模拟输入。"""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ashare_size.backtest.period_reader import read_phase_csv, validate_periods, spec_digest
from ashare_size.backtest.cost_ledger import rebalance


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "configs/research_periods.json").read_text(encoding="utf-8"))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "SIM-periods.csv"
        self.rows = pd.DataFrame([
            {"stock_id": "SIM000001", "signal_month": "2021-11", "return_month": "2021-12", "entry_date": "2021-11-30", "exit_date": "2021-12-31", "source": "SIMULATED"},
            {"stock_id": "SIM000001", "signal_month": "2021-12", "return_month": "2022-01", "entry_date": "2021-12-31", "exit_date": "2022-01-31", "source": "SIMULATED"},
            {"stock_id": "SIM000001", "signal_month": "2024-12", "return_month": "2025-01", "entry_date": "2024-12-31", "exit_date": "2025-01-31", "source": "SIMULATED"},
        ])

    def write(self, rows=None):
        (self.rows if rows is None else rows).to_csv(self.path, index=False)

    def read(self, phase="development", **kwargs):
        return read_phase_csv(self.path, phase=phase, config=self.config, **kwargs)

    def test_uses_return_month_not_signal_month(self):
        self.write()
        self.assertEqual(self.read().return_month.tolist(), ["2021-12"])
        self.assertEqual(self.read("validation").signal_month.tolist(), ["2021-12"])

    def test_final_gate_blocks_before_any_file_read(self):
        with patch("ashare_size.backtest.period_reader.pd.read_csv") as reader:
            with self.assertRaises(PermissionError):
                self.read("final_test")
            reader.assert_not_called()

    def release(self):
        self.config.update(final_test_released=True, final_test_data_coverage_audited=True, reader_enforcement_implemented=True)
        spec = {"factors": ["toy"], "universe": ["SIM000001"], "costs": [0, 10, 30]}
        return {"status": "frozen", "specification": spec, "specification_sha256": spec_digest(spec),
                "code_commit": "a"*40, "data_snapshot": "SIM-only", "frozen_at": "SIM-test",
                "approvals": {"A": True, "B": True},
                "exposure": {r: {"seen_performance": False, "used_for_selection": False,
                                  "recorded_at": "SIM-test", "statement": "unit test"} for r in ["A", "B"]}}

    def test_final_release_needs_frozen_spec_and_both_approvals(self):
        self.write()
        freeze = self.release()
        self.assertEqual(self.read("final_test", freeze=freeze).signal_month.tolist(), ["2024-12"])
        for field in ("approvals", "exposure", "specification"):
            bad = copy.deepcopy(freeze)
            if field == "approvals": bad[field]["A"] = False
            elif field == "exposure": bad[field]["A"]["seen_performance"] = "unknown"
            else: bad[field]["costs"] = [0]
            with self.subTest(field=field), self.assertRaises(PermissionError):
                self.read("final_test", freeze=bad)

    def test_config_flag_alone_cannot_release(self):
        self.config["final_test_released"] = True
        with self.assertRaises(PermissionError): self.read("final_test")

    def test_overlap_and_gap_config_rejected(self):
        for value in ("2021-12", "2022-02"):
            c = copy.deepcopy(self.config)
            c["phases"][1]["start"] = value
            with self.assertRaises(ValueError): validate_periods(c)

    def test_execution_cross_boundary_label_purged_from_fit(self):
        rows = self.rows.iloc[:1].copy()
        rows["signal_date"] = "2021-11-30"
        rows["entry_date"] = "2021-12-01"
        rows["exit_date"] = "2022-01-04"
        self.write(rows)
        self.assertEqual(len(self.read(mode="execution")), 1)
        self.assertTrue(self.read(mode="execution", purpose="fit").empty)

    def test_stability_cannot_be_used_for_selection(self):
        with self.assertRaises(PermissionError): self.read("stability", purpose="selection")

    def test_future_bad_numeric_labels_do_not_affect_development(self):
        self.rows["next_close_adjusted"] = ["101", "102", "unparsed-2025-secret"]
        self.write()
        out = self.read(chunksize=1)
        self.assertEqual(out.next_close_adjusted.tolist(), ["101"])

    def test_a_factor_panel_metadata_adapter(self):
        rows = self.rows.rename(columns={"return_month": "research_return_month", "entry_date": "asof_date", "exit_date": "next_asof_date"}).drop(columns="source")
        rows["stock_id"] = "000001"
        self.write(rows)
        self.assertEqual(self.read(data_kind="REAL").stock_id.tolist(), ["000001"])
        with self.assertRaises(ValueError): self.read()

    def test_duplicates_across_chunks_and_bad_date_rejected(self):
        self.write(pd.concat([self.rows, self.rows.iloc[[0]]]))
        with self.assertRaises(ValueError): self.read(chunksize=1)
        rows = self.rows.copy(); rows.loc[0, "exit_date"] = "2022-01-31"
        self.write(rows)
        with self.assertRaises(ValueError): self.read()


class LedgerTests(unittest.TestCase):
    def run_ledger(self, **kwargs):
        defaults = dict(quantities={}, cash=100, prices={"SIM-A": 10},
                        target_weights={"SIM-A": 1}, tradable={"SIM-A": True}, cost_bps=10)
        defaults.update(kwargs)
        return rebalance(**defaults)

    def test_initial_cost_reserved_and_cash_conserved(self):
        r = self.run_ledger()
        self.assertAlmostEqual(r.audit["post_equity"], 100/1.001, places=9)
        self.assertAlmostEqual(r.audit["fees"], 100-100/1.001, places=9)
        self.assertGreaterEqual(r.cash, 0)

    def test_zero_trade_means_zero_cost(self):
        r = self.run_ledger(quantities={"SIM-A": 10}, cash=0)
        self.assertEqual(r.audit["fees"], 0)
        self.assertEqual(r.audit["turnover_two_way"], 0)

    def test_drift_requires_actual_rebalancing(self):
        r = self.run_ledger(quantities={"A": 5, "B": 5}, cash=0,
                            prices={"A": 12, "B": 10}, target_weights={"A": .5, "B": .5},
                            tradable={"A": True, "B": True})
        self.assertGreater(r.audit["fees"], 0)
        self.assertAlmostEqual(r.trades[0]["pre_weight"], 60/110)
        self.assertAlmostEqual(r.trades[0]["post_weight"], .5)
        self.assertAlmostEqual(r.audit["post_equity"]+r.audit["fees"], 110)

    def test_all_cash_liquidation_charges_sales(self):
        r = self.run_ledger(quantities={"SIM-A": 10}, cash=0, target_weights={})
        self.assertAlmostEqual(r.cash, 99.9)
        self.assertAlmostEqual(r.quantities["SIM-A"], 0)

    def test_halted_holding_retained_no_cash_borrow(self):
        r = self.run_ledger(quantities={"A": 10}, cash=0, prices={"A": 10, "B": 10},
                            target_weights={"B": 1}, tradable={"A": False, "B": True})
        self.assertEqual(r.quantities["A"], 10)
        self.assertEqual(r.quantities.get("B", 0), 0)
        self.assertEqual(r.audit["fees"], 0)
        self.assertIn("unfilled_not_tradable", [x["status"] for x in r.trades])

    def test_halted_buy_does_not_redistribute_its_weight(self):
        r = self.run_ledger(prices={"A": 10, "B": 10}, target_weights={"A": .5, "B": .5},
                            tradable={"A": False, "B": True})
        self.assertNotIn("A", r.quantities)
        self.assertGreater(r.cash, 49)

    def test_cost_scenarios_and_no_input_mutation(self):
        costs = [self.run_ledger(cost_bps=c).audit["post_equity"] for c in (0, 10, 30)]
        self.assertGreater(costs[0], costs[1]); self.assertGreater(costs[1], costs[2])
        q = {"SIM-A": 10}; self.run_ledger(quantities=q, cash=0)
        self.assertEqual(q, {"SIM-A": 10})

    def test_invalid_prices_weights_cash_and_states(self):
        for kwargs in [dict(cash=-1), dict(prices={"SIM-A": 0}), dict(prices={}),
                       dict(target_weights={"SIM-A": 1.1}), dict(tradable={"SIM-A": "false"}),
                       dict(cost_bps=float("nan"))]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): self.run_ledger(**kwargs)


if __name__ == "__main__":
    unittest.main()
