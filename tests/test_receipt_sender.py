from decimal import Decimal

import pytest

from src.receipt_sender import ReceiptRejected, ReceiptRequest, TenantStore, issue_receipt


class NoNetwork:
    def generate_receipt(self, request, tenant):
        raise AssertionError("the business decision should reject before a request")


def test_zero_payment_is_rejected_for_active_tenant():
    store = TenantStore()
    store.onboard_tenant("t-1", "Acme")
    store.activate_account("t-1")
    request = ReceiptRequest("t-1", "billing@acme.test", "INV-1", Decimal("0"))

    with pytest.raises(ReceiptRejected):
        issue_receipt(request, store, NoNetwork())
