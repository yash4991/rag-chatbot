---
doc_id: HB-011
title: REST API Conventions
department: Engineering
acl_groups: [engineering]
updated_at: 2025-10-30
owner: Architecture Group
---
# REST API Conventions

All public and internal HTTP APIs follow these conventions. The API linter (`qf api lint`) checks most of them in CI.

## URLs

- Use plural nouns: `/v2/orders`, `/v2/orders/{id}/refunds`.
- Use kebab-case for multi-word paths: `/v2/shipping-rates`.
- Never put verbs in URLs, except for actions that are not CRUD, which use a sub-resource: `POST /v2/orders/{id}/cancel`.

## JSON

- Field names use `snake_case`.
- Timestamps are ISO 8601 strings in UTC, for example `2026-03-01T14:30:00Z`.
- Money is an object with an integer amount in minor units and a currency: `{"amount": 1999, "currency": "USD"}`. Never use floating point for money.
- IDs are strings with a type prefix: `ord_...`, `pay_...`, `usr_...`.

## Pagination

List endpoints use cursor pagination: `?limit=50&cursor=<next_cursor>`. The default `limit` is 50 and the maximum is 200. Responses include `next_cursor`, which is `null` on the last page. Offset pagination is not allowed for new endpoints.

## Errors

Errors return a JSON body:

```json
{"error": {"code": "QF-ORD-1004", "message": "Order is already cancelled", "request_id": "req_8f2c..."}}
```

Codes are listed in [Error codes](error-codes.md). Always include the `request_id` so support can find the logs.

## Status codes

Use 200 for reads, 201 for creates, 202 for accepted async work, 204 for deletes, 400 for validation errors, 401/403 for auth, 404 for unknown resources, 409 for conflicts, 422 for business-rule failures and 429 for rate limits.
