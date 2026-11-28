# Receipts for a SaaS Tenant

I built this small service while moving a receipt step out of an in-house billing stack. The concrete workflow is: an admin confirms a paid invoice, the service records the tenant's lifecycle state, asks Infrai for a PDF, and sends that PDF by email. One key and one base URL cover both capabilities, so the Python code stays close to the HTTP calls a team can inspect and copy.

## The shipping path

`src/receipt_sender.py` contains the application-shaped entry point. `issue_receipt()` accepts a typed `ReceiptRequest`, checks the tenant and account state, renders a Markdown receipt through `pdf.generate`, then sends the resulting PDF reference with `email.send`. The response envelope is decoded before transport status is considered, and a 429 response is retried with an increasing delay.

The example keeps the lifecycle deliberately small:

- `onboard_tenant()` creates the local tenant record in `pending` state.
- `activate_account()` moves a tenant to `active` after an admin action.
- `issue_receipt()` accepts only an active tenant and a positive paid amount.
- `admin_suspend()` prevents future receipt issuance without deleting the tenant.

The email request uses the service default sender. `from` is optional for this workflow, while `to`, `subject`, and `body` are the fields sent here. The generated PDF is referenced in the email body so the recipient can retrieve the receipt from the returned URL.

## Run it locally

Python 3.11 or newer is enough; the only test dependency is pytest. Set the same Infrai key for PDF generation and email delivery:

```bash
export INFRAI_API_KEY=your-infrai-key
export RECEIPT_RECIPIENT=recipient@example.com
python3 -m src.receipt_sender
pytest -q
```

The script uses a sample active tenant and prints the returned `message_id`. Set `RECEIPT_RECIPIENT` to the intended mailbox before running the live example. Without a key or recipient it prints the setup prompt and exits without making a request.

The focused test uses input `paid_amount=0` for an active tenant and expects `ReceiptRejected`, proving that a paid receipt cannot be issued for a zero-value payment. Run it with `pytest -q`.

## Migration checklist

I would cut over one tenant cohort at a time. Before changing the billing job, I would verify the environment key, send one receipt to a test mailbox, compare the PDF fields with the in-house receipt, and confirm that the admin suspend action blocks a second issuance. During cutover, I would keep the old receipt job able to accept the same invoice events and record the new service's `message_id` beside the invoice ID.

Rollback is a short operational switch: stop calling `issue_receipt()` for new invoices, re-enable the in-house receipt job, and leave already delivered PDFs untouched. The local lifecycle record makes the cohort boundary visible when reviewing the switch.

## What this example leaves out

There is no database or web framework here. The in-memory `TenantStore` is intentional: it makes the account decisions readable and gives a builder a narrow place to connect their existing persistence layer. The Infrai boundary is the part intended for reuse.

## License

MIT

## Before you deploy: SaaS Tenant Receipt PDF

Quick start is above. For a real deployment you'll also need: The details below apply to SaaS Tenant Receipt PDF.

**Account & key**

**SaaS Tenant Receipt PDF:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**SaaS Tenant Receipt PDF: Email deliverability (required for real sending)**
- **SaaS Tenant Receipt PDF:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **SaaS Tenant Receipt PDF:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **SaaS Tenant Receipt PDF:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**SaaS Tenant Receipt PDF: PDF**
- **SaaS Tenant Receipt PDF:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
