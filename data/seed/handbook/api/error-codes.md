---
doc_id: HB-012
title: API Error Codes
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-05
owner: Architecture Group
---
# API Error Codes

Every API error has a stable code in the form `QF-<DOMAIN>-<NUMBER>`. Codes never change meaning once published. Support and on-call engineers use this page to diagnose customer reports.

## Authentication (QF-AUTH)

| Code | HTTP | Meaning | Fix |
| --- | --- | --- | --- |
| QF-AUTH-4010 | 401 | Missing or malformed `Authorization` header | Send `Authorization: Bearer <token>` |
| QF-AUTH-4011 | 401 | Access token expired | Refresh the token |
| QF-AUTH-4012 | 401 | Refresh token reused; token family revoked | User must sign in again |
| QF-AUTH-4031 | 403 | API key lacks the required scope | Create a key with the right scope |

## Orders (QF-ORD)

| Code | HTTP | Meaning |
| --- | --- | --- |
| QF-ORD-1001 | 404 | Order not found |
| QF-ORD-1002 | 422 | Cart is empty |
| QF-ORD-1003 | 422 | Order expired before payment (15-minute limit) |
| QF-ORD-1004 | 409 | Order is already cancelled |
| QF-ORD-1005 | 422 | Order already shipped; cannot cancel, use a refund |

## Payments (QF-PAY)

| Code | HTTP | Meaning |
| --- | --- | --- |
| QF-PAY-2001 | 402 | Card declined by the issuer |
| QF-PAY-2003 | 504 | Payment provider timed out (after 3 retries) |
| QF-PAY-2007 | 422 | Refund exceeds captured amount |
| QF-PAY-2008 | 422 | Refund window of 180 days has passed |
| QF-PAY-2009 | 409 | Idempotency key reused with a different request body |

## Inventory (QF-INV)

| Code | HTTP | Meaning |
| --- | --- | --- |
| QF-INV-3001 | 409 | Insufficient stock |
| QF-INV-3002 | 404 | Unknown SKU |
| QF-INV-3005 | 410 | Reservation expired |

## Rate limits (QF-RATE)

| Code | HTTP | Meaning |
| --- | --- | --- |
| QF-RATE-4290 | 429 | Rate limit exceeded; wait for the `Retry-After` seconds |
