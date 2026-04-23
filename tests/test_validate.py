"""
tests/test_validate.py — Unit Tests for Validation Rules
==========================================================
Tests every atomic check function and every row-level validator.
Run with:   pytest tests/ -v
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import pytest

from src.validate import (
    is_not_null, is_valid_email, is_valid_date,
    is_positive_amount, is_within_max, is_valid_enum,
    check_customer, check_order, check_payment,
)
from src.config import VALID_ORDER_STATUSES, VALID_PAYMENT_METHODS


# ─────────────────────────────────────────────────────────────────────────────
# is_not_null
# ─────────────────────────────────────────────────────────────────────────────
class TestIsNotNull:
    def test_normal_string(self):      assert is_not_null("hello")
    def test_none(self):               assert not is_not_null(None)
    def test_nan(self):                assert not is_not_null(float("nan"))
    def test_empty_string(self):       assert not is_not_null("")
    def test_whitespace(self):         assert not is_not_null("   ")
    def test_string_none(self):        assert not is_not_null("None")
    def test_number(self):             assert is_not_null(42)
    def test_zero(self):               assert is_not_null(0)


# ─────────────────────────────────────────────────────────────────────────────
# is_valid_email
# ─────────────────────────────────────────────────────────────────────────────
class TestIsValidEmail:
    def test_simple(self):             assert is_valid_email("alice@gmail.com")
    def test_with_dot(self):           assert is_valid_email("alice.smith@co.uk")
    def test_with_plus(self):          assert is_valid_email("alice+tag@mail.com")
    def test_missing_at(self):         assert not is_valid_email("alicegmail.com")
    def test_missing_domain(self):     assert not is_valid_email("alice@")
    def test_double_at(self):          assert not is_valid_email("a@@b.com")
    def test_none(self):               assert not is_valid_email(None)
    def test_empty(self):              assert not is_valid_email("")
    def test_no_tld(self):             assert not is_valid_email("alice@company")


# ─────────────────────────────────────────────────────────────────────────────
# is_valid_date
# ─────────────────────────────────────────────────────────────────────────────
class TestIsValidDate:
    def test_valid(self):              assert is_valid_date("2024-06-15")
    def test_boundary(self):           assert is_valid_date("2023-01-01")
    def test_slashes(self):            assert not is_valid_date("06/15/2024")
    def test_dmy(self):                assert not is_valid_date("15-06-2024")
    def test_bad_month(self):          assert not is_valid_date("2024-13-01")
    def test_bad_day(self):            assert not is_valid_date("2024-01-32")
    def test_garbage(self):            assert not is_valid_date("not-a-date")
    def test_none(self):               assert not is_valid_date(None)
    def test_empty(self):              assert not is_valid_date("")


# ─────────────────────────────────────────────────────────────────────────────
# is_positive_amount
# ─────────────────────────────────────────────────────────────────────────────
class TestIsPositiveAmount:
    def test_positive_float(self):     assert is_positive_amount("99.99")
    def test_positive_int(self):       assert is_positive_amount("100")
    def test_minimum(self):            assert is_positive_amount("0.01")
    def test_zero(self):               assert not is_positive_amount("0")
    def test_negative(self):           assert not is_positive_amount("-10.00")
    def test_none(self):               assert not is_positive_amount(None)
    def test_text(self):               assert not is_positive_amount("abc")
    def test_float_input(self):        assert is_positive_amount(25.5)


# ─────────────────────────────────────────────────────────────────────────────
# is_within_max
# ─────────────────────────────────────────────────────────────────────────────
class TestIsWithinMax:
    def test_normal(self):             assert is_within_max("999.00")
    def test_at_max(self):             assert is_within_max("50000.00")
    def test_over_max(self):           assert not is_within_max("50000.01")
    def test_none(self):               assert not is_within_max(None)


# ─────────────────────────────────────────────────────────────────────────────
# is_valid_enum
# ─────────────────────────────────────────────────────────────────────────────
class TestIsValidEnum:
    def test_valid_status(self):
        for s in VALID_ORDER_STATUSES:
            assert is_valid_enum(s, VALID_ORDER_STATUSES)

    def test_case_insensitive(self):
        assert is_valid_enum("PENDING", VALID_ORDER_STATUSES)
        assert is_valid_enum("Completed", VALID_ORDER_STATUSES)

    def test_invalid(self):
        assert not is_valid_enum("shipped", VALID_ORDER_STATUSES)

    def test_none(self):
        assert not is_valid_enum(None, VALID_ORDER_STATUSES)

    def test_valid_payment(self):
        for m in VALID_PAYMENT_METHODS:
            assert is_valid_enum(m, VALID_PAYMENT_METHODS)


# ─────────────────────────────────────────────────────────────────────────────
# check_customer
# ─────────────────────────────────────────────────────────────────────────────
class TestCheckCustomer:
    def _good(self):
        return pd.Series({
            "customer_id": "1", "first_name": "Alice", "last_name": "Smith",
            "email": "alice@gmail.com", "city": "New York", "signup_date": "2024-01-15",
        })

    def test_valid_passes(self):
        assert check_customer(self._good()) == []

    def test_missing_email(self):
        r = self._good(); r["email"] = None
        assert any("MISSING" in x and "email" in x for x in check_customer(r))

    def test_bad_email(self):
        r = self._good(); r["email"] = "not-an-email"
        assert any("INVALID_EMAIL" in x for x in check_customer(r))

    def test_bad_date(self):
        r = self._good(); r["signup_date"] = "32/13/9999"
        assert any("INVALID_DATE" in x for x in check_customer(r))

    def test_missing_name(self):
        r = self._good(); r["first_name"] = None
        assert any("first_name" in x for x in check_customer(r))

    def test_multiple_failures(self):
        r = self._good(); r["email"] = None; r["signup_date"] = "bad"
        assert len(check_customer(r)) >= 2


# ─────────────────────────────────────────────────────────────────────────────
# check_order
# ─────────────────────────────────────────────────────────────────────────────
class TestCheckOrder:
    CIDS = {"1", "2", "3"}

    def _good(self):
        return pd.Series({
            "order_id": "10", "customer_id": "1",
            "product_category": "Books", "amount": "199.99",
            "order_date": "2024-06-01", "status": "completed",
        })

    def test_valid_passes(self):
        assert check_order(self._good(), self.CIDS) == []

    def test_negative_amount(self):
        r = self._good(); r["amount"] = "-50"
        assert any("INVALID_AMOUNT" in x for x in check_order(r, self.CIDS))

    def test_zero_amount(self):
        r = self._good(); r["amount"] = "0"
        assert any("INVALID_AMOUNT" in x for x in check_order(r, self.CIDS))

    def test_fk_violation(self):
        r = self._good(); r["customer_id"] = "9999"
        assert any("FK_VIOLATION" in x for x in check_order(r, self.CIDS))

    def test_invalid_status(self):
        r = self._good(); r["status"] = "shipped"
        assert any("INVALID_STATUS" in x for x in check_order(r, self.CIDS))

    def test_bad_date(self):
        r = self._good(); r["order_date"] = "2024-99-01"
        assert any("INVALID_DATE" in x for x in check_order(r, self.CIDS))


# ─────────────────────────────────────────────────────────────────────────────
# check_payment
# ─────────────────────────────────────────────────────────────────────────────
class TestCheckPayment:
    OIDS = {"10", "11", "12"}

    def _good(self):
        return pd.Series({
            "payment_id": "1", "order_id": "10",
            "payment_method": "credit_card",
            "paid_amount": "199.99", "payment_date": "2024-06-02",
        })

    def test_valid_passes(self):
        assert check_payment(self._good(), self.OIDS) == []

    def test_bad_method(self):
        r = self._good(); r["payment_method"] = "cash"
        assert any("INVALID_PAYMENT_METHOD" in x for x in check_payment(r, self.OIDS))

    def test_fk_violation(self):
        r = self._good(); r["order_id"] = "9999"
        assert any("FK_VIOLATION" in x for x in check_payment(r, self.OIDS))

    def test_bad_date(self):
        r = self._good(); r["payment_date"] = None
        assert any("INVALID_DATE" in x for x in check_payment(r, self.OIDS))

    def test_negative_amount(self):
        r = self._good(); r["paid_amount"] = "-5"
        assert any("INVALID_AMOUNT" in x for x in check_payment(r, self.OIDS))
