#pip install matplotlib tkcalendar python-dateutil
import os
import sys
import unittest

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import core
import db


class SourceRuleTests(unittest.TestCase):
    def test_core_has_no_db_or_ui_import(self):
        with open(os.path.join(SRC_DIR, "core.py"), "r", encoding="utf-8") as f:
            source = f.read()
        self.assertNotRegex(
            source,
            r"\b(?:import|from)\s+(?:sqlite3|tkinter|matplotlib|db)\b",
        )

    def test_no_except_exception_or_bind_all_in_py_files(self):
        bad_except = "except" + r"\s+" + "Exception"
        bad_bind = "bind" + "_all"
        for name in os.listdir(SRC_DIR):
            if not name.endswith(".py") or name == "tests.py":
                continue
            with open(os.path.join(SRC_DIR, name), "r", encoding="utf-8") as f:
                source = f.read()
            self.assertNotRegex(source, bad_except, msg=name)
            self.assertNotRegex(source, bad_bind, msg=name)


class CoreTests(unittest.TestCase):
    def test_month_end_and_leap_year_anchor(self):
        self.assertEqual(
            core.calc_next_billing_date("2024-01-31", "MONTH", 1, "2024-02-01"),
            "2024-02-29",
        )
        self.assertEqual(
            core.calc_next_billing_date("2024-01-31", "MONTH", 1, "2024-03-01"),
            "2024-03-31",
        )
        self.assertEqual(
            core.calc_next_billing_date("2025-01-31", "MONTH", 1, "2025-03-01"),
            "2025-03-31",
        )

    def test_next_billing_past_today_future(self):
        self.assertEqual(
            core.calc_next_billing_date("2026-01-10", "MONTH", 1, "2026-03-15"),
            "2026-04-10",
        )
        self.assertEqual(
            core.calc_next_billing_date("2026-03-15", "MONTH", 1, "2026-03-15"),
            "2026-04-15",
        )
        self.assertEqual(
            core.calc_next_billing_date("2026-04-01", "MONTH", 1, "2026-03-15"),
            "2026-04-01",
        )

    def test_today_billing_month_counts_once_in_month_window(self):
        started_today = [{
            "cycle_unit": "MONTH",
            "cycle_interval": 1,
            "start_date": "2026-12-20",
            "amount": -100,
            "is_active": 1,
            "category_name": "AI工具",
            "color_hex": "#4A90E2",
        }]
        self.assertEqual(
            core.sum_net_subscription(started_today, "MONTH", "2026-12-20"),
            -100,
        )

        billed_today = [{
            "cycle_unit": "MONTH",
            "cycle_interval": 1,
            "start_date": "2026-11-20",
            "amount": -100,
            "is_active": 1,
            "category_name": "AI工具",
            "color_hex": "#4A90E2",
        }]
        self.assertEqual(
            core.sum_net_subscription(billed_today, "MONTH", "2026-12-20"),
            -100,
        )
        self.assertEqual(
            core.sum_net_subscription(billed_today, "DAY", "2026-12-20"),
            -100,
        )
        self.assertEqual(
            core.sum_net_subscription(billed_today, "WEEK", "2026-12-20"),
            0,
        )

    def test_normalize_amount_rejects_invalid(self):
        self.assertEqual(core.normalize_amount("EXPENSE", "100"), -100)
        self.assertEqual(core.normalize_amount("INCOME", "100"), 100)
        for raw in ("0", "-5", "100.5", "100.0", 100.0, "abc", "", None, True):
            with self.assertRaises(ValueError):
                core.normalize_amount("EXPENSE", raw)
        with self.assertRaises(ValueError):
            core.normalize_amount("OTHER", "100")

    def test_half_year_single_only_in_year_window(self):
        txs = [{
            "cycle_unit": None,
            "start_date": "2026-05-01",
            "amount": -10000,
            "is_active": 1,
            "category_name": "其他",
            "color_hex": "#95A5A6",
        }]
        self.assertEqual(core.sum_net_single(txs, "MONTH", "2026-12-20"), 0)
        self.assertEqual(core.sum_net_single(txs, "YEAR", "2026-12-20"), -10000)

    def test_sort_empty_last_both_directions(self):
        rows = [
            {"title": "b", "amount": 10, "display_next_billing": "2026-12-20"},
            {"title": "a", "amount": 30, "display_next_billing": None},
            {"title": "c", "amount": 20, "display_next_billing": "2026-12-25"},
        ]
        asc = core.sort_rows(rows, "next_billing_date", descending=False)
        self.assertEqual([r["title"] for r in asc], ["b", "c", "a"])
        desc = core.sort_rows(rows, "next_billing_date", descending=True)
        self.assertEqual([r["title"] for r in desc], ["c", "b", "a"])

    def test_analyze_alerts_and_inactive_days(self):
        txs = [{
            "cycle_unit": "MONTH",
            "cycle_interval": 1,
            "start_date": "2026-11-22",
            "amount": -650,
            "necessity_stars": 2,
            "is_active": 1,
            "deactivated_date": None,
        }]
        rows = core.analyze_alerts(txs, "2026-12-20")
        self.assertTrue(rows[0]["is_urgent"])
        self.assertTrue(rows[0]["is_leakage"])
        self.assertEqual(rows[0]["row_tag"], "urgent")

        stopped = [{
            "cycle_unit": "MONTH",
            "cycle_interval": 1,
            "start_date": "2026-10-10",
            "amount": -99,
            "necessity_stars": 3,
            "is_active": 0,
            "deactivated_date": "2026-12-15",
        }]
        rows = core.analyze_alerts(stopped, "2026-12-20")
        self.assertEqual(rows[0]["inactive_days"], 5)
        self.assertEqual(rows[0]["display_next_billing"], None)


class DbIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")

    def tearDown(self):
        self.conn.close()

    def test_seed_balances_and_transaction_effects(self):
        self.assertEqual(db.get_balance(self.conn, 1), 34650)
        self.assertEqual(db.get_balance(self.conn, 2), 9880)

        tx_id = db.add_transaction(
            self.conn,
            user_id=1,
            title="測試支出",
            amount=-200,
            category_id=1,
            cycle_unit=None,
            start_date="2026-12-20",
        )
        self.assertEqual(db.get_balance(self.conn, 1), 34450)

        db.delete_transaction(self.conn, tx_id)
        self.assertEqual(db.get_balance(self.conn, 1), 34650)

        db.delete_transaction(self.conn, 1)
        self.assertEqual(db.get_balance(self.conn, 1), 34650)

    def test_toggle_subscription_and_renewal(self):
        ok, err = db.toggle_subscription(self.conn, 1, "2026-12-20")
        self.assertTrue(ok)
        self.assertIsNone(err)
        row = self.conn.execute(
            "SELECT is_active, deactivated_date, start_date FROM Transactions WHERE tx_id=1"
        ).fetchone()
        self.assertEqual(row["is_active"], 0)
        self.assertEqual(row["deactivated_date"], "2026-12-20")

        ok, err = db.toggle_subscription(self.conn, 1, "2026-12-25")
        self.assertTrue(ok)
        row = self.conn.execute(
            "SELECT is_active, deactivated_date, start_date FROM Transactions WHERE tx_id=1"
        ).fetchone()
        self.assertEqual(row["is_active"], 1)
        self.assertIsNone(row["deactivated_date"])
        self.assertEqual(row["start_date"], "2026-12-25")

        ok, err = db.toggle_subscription(self.conn, 4, "2026-12-25")
        self.assertFalse(ok)

    def test_account_isolation(self):
        u1 = db.list_transactions(self.conn, 1)
        u2 = db.list_transactions(self.conn, 2)
        self.assertTrue(all(tx["user_id"] == 1 for tx in u1))
        self.assertTrue(all(tx["user_id"] == 2 for tx in u2))

    def test_new_user_gets_default_eight_categories(self):
        uid, err = db.register(self.conn, "newuser", "pw", 500)
        self.assertIsNone(err)
        cats = db.list_categories(self.conn, uid)
        self.assertEqual(len(cats), 8)


if __name__ == "__main__":
    unittest.main()