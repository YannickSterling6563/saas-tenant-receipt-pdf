from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


class ReceiptRejected(ValueError):
    """The tenant is not allowed to receive this receipt yet."""


class InfraiError(RuntimeError):
    """An Infrai envelope reported an application error."""


@dataclass(frozen=True)
class ReceiptRequest:
    tenant_id: str
    recipient: str
    invoice_id: str
    paid_amount: Decimal
    currency: str = "USD"


@dataclass
class Tenant:
    tenant_id: str
    company_name: str
    state: str = "pending"


class TenantStore:
    def __init__(self) -> None:
        self._tenants: dict[str, Tenant] = {}

    def onboard_tenant(self, tenant_id: str, company_name: str) -> Tenant:
        tenant = Tenant(tenant_id, company_name)
        self._tenants[tenant_id] = tenant
        return tenant

    def activate_account(self, tenant_id: str) -> Tenant:
        tenant = self._tenants[tenant_id]
        tenant.state = "active"
        return tenant

    def admin_suspend(self, tenant_id: str) -> Tenant:
        tenant = self._tenants[tenant_id]
        tenant.state = "suspended"
        return tenant

    def get(self, tenant_id: str) -> Tenant:
        return self._tenants[tenant_id]


class InfraiClient:
    base_url = "https://api.infrai.cc/v1"

    def __init__(self, key: str | None = None, opener: Any = urllib.request.urlopen) -> None:
        self.key = key or os.environ.get("INFRAI_API_KEY", "")
        self.opener = opener
        if not self.key:
            raise ValueError("Set INFRAI_API_KEY before issuing a receipt")

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            method="POST",
        )
        for attempt in range(4):
            try:
                response = self.opener(request)
                raw = response.read().decode("utf-8")
                status = response.status
                retry_after = response.headers.get("Retry-After")
            except urllib.error.HTTPError as error:
                raw = error.read().decode("utf-8")
                status = error.code
                retry_after = error.headers.get("Retry-After")
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                if status == 429 and attempt < 3:
                    time.sleep(float(retry_after or 2**attempt))
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error)
            return envelope
        raise InfraiError("REQUEST_REJECTED", {"message": "request was not accepted"})

    def generate_receipt(self, request: ReceiptRequest, tenant: Tenant) -> dict[str, Any]:
        markdown = (f"# Payment receipt\n\nTenant: {tenant.company_name}\n"
                    f"Invoice: {request.invoice_id}\nAmount: {request.paid_amount} {request.currency}\n")
        return self._post("/pdf/generate", {"markdown": markdown, "page_size": "A4", "orientation": "portrait", "store": True})

    def send_receipt(self, request: ReceiptRequest, pdf: dict[str, Any]) -> dict[str, Any]:
        url = pdf.get("data", {}).get("url", "")
        body = f"Your receipt for invoice {request.invoice_id} is ready: {url}"
        return self._post("/email/send", {"to": request.recipient, "subject": "Payment receipt", "body": body})


def issue_receipt(request: ReceiptRequest, store: TenantStore, client: InfraiClient) -> str:
    tenant = store.get(request.tenant_id)
    if tenant.state != "active" or request.paid_amount <= 0:
        raise ReceiptRejected("receipt requires an active tenant and a positive payment")
    pdf = client.generate_receipt(request, tenant)
    email = client.send_receipt(request, pdf)
    return str(email["data"]["message_id"])


def main() -> int:
    if not os.environ.get("INFRAI_API_KEY"):
        print("Set INFRAI_API_KEY before running the example.")
        return 0
    recipient = os.environ.get("RECEIPT_RECIPIENT")
    if not recipient:
        print("Set RECEIPT_RECIPIENT before running the example.")
        return 0
    store = TenantStore()
    store.onboard_tenant("tenant-demo", "Northstar Analytics")
    store.activate_account("tenant-demo")
    request = ReceiptRequest("tenant-demo", recipient, "INV-1042", Decimal("249.00"))
    print(f"receipt email message_id={issue_receipt(request, store, InfraiClient())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
