---
doc_id: HB-008
title: Payments Service
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-14
owner: Payments Team
---
# Payments Service

payments-service authorises card payments, captures funds, issues refunds and sends payouts to merchants. It talks to our payment provider, **PayLink**.

- **Repository:** `quillfield/payments-service` (Kotlin, Spring Boot)
- **Owner:** Payments Team (#team-payments)
- **Code review:** changes need **two approvals**; one must be from the Payments Team.
- **Compliance:** in PCI DSS scope. Card numbers never reach our systems; PayLink returns a token.

## Idempotency

Every write endpoint requires an `Idempotency-Key` header (a UUID). Repeating a request with the same key within **24 hours** returns the original response instead of charging twice. A request with the same key but a different body fails with `QF-PAY-2009`.

## Refunds

- Refunds can be full or partial, up to the captured amount.
- Refunds are allowed up to **180 days** after capture.
- Refunds above 10,000 USD need approval from a Payments Team lead in the admin console.

## Retries and timeouts

Calls to PayLink time out after **8 seconds** and are retried up to 3 times with exponential backoff, always with the same idempotency key.

## Payouts

Merchant payouts run daily at 02:00 UTC. A failed payout raises `PayoutBatchFailed` and is retried automatically at 06:00 UTC.
