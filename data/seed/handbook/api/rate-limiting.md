---
doc_id: HB-013
title: API Rate Limiting
department: Engineering
acl_groups: [engineering]
updated_at: 2026-01-12
owner: Identity Team
---
# API Rate Limiting

auth-gateway limits how many requests each client can send, to protect the platform from overload and abuse.

## Default limits

| Client type | Sustained limit | Burst |
| --- | --- | --- |
| Merchant API key (standard plan) | 600 requests per minute | 100 |
| Merchant API key (enterprise plan) | 3,000 requests per minute | 500 |
| Signed-in storefront user | 120 requests per minute | 30 |
| Anonymous (by IP address) | 60 requests per minute | 20 |

Limits use a token bucket per client, stored in Redis. The burst is the number of requests allowed instantly before the sustained rate applies.

## Response headers

Every response includes:

- `X-RateLimit-Limit`: the sustained limit per minute
- `X-RateLimit-Remaining`: requests left in the current window
- `X-RateLimit-Reset`: seconds until the bucket is full again

When the limit is exceeded the gateway returns **HTTP 429** with error `QF-RATE-4290` and a `Retry-After` header in seconds.

## Raising a limit

Merchants on the standard plan can request a temporary increase through their account manager. Increases above 3,000 requests per minute need approval from the Identity Team and a capacity check by the on-call SRE.

## Internal traffic

Service-to-service calls inside the cluster do not pass through the gateway and are not rate limited; each service protects itself with concurrency limits instead.
