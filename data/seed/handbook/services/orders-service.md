---
doc_id: HB-007
title: Orders Service
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-25
owner: Checkout Team
---
# Orders Service

orders-service manages carts, checkout and the order lifecycle.

- **Repository:** `quillfield/orders-service` (Go)
- **Owner:** Checkout Team (#team-checkout)
- **Database:** Postgres `orders` (primary in each region, two read replicas)

## Order states

| State | Meaning | Next states |
| --- | --- | --- |
| `pending` | Checkout started, stock reserved | `paid`, `expired` |
| `paid` | Payment authorised | `fulfilled`, `cancelled` |
| `fulfilled` | Shipped to the customer | `refunded` |
| `expired` | Not paid within 15 minutes; stock released | none |
| `cancelled` | Cancelled before shipping | `refunded` |
| `refunded` | Money returned (fully or partially) | none |

## Key endpoints

- `POST /v2/checkout`: creates an order in `pending` and reserves stock.
- `GET /v2/orders/{id}`: returns an order.
- `POST /v2/orders/{id}/cancel`: cancels a paid, unshipped order.

## Stuck orders

Orders stuck in `pending` for more than 30 minutes trigger the `OrdersStuckPending` alert. The usual cause is payments-service timing out. Check payments-service latency first, then run:

```bash
qf orders reconcile --region us-east --older-than 30m
```

This re-checks each stuck order with payments-service and moves it to `paid` or `expired`.

## Service level objectives

Availability **99.9%** per month; `POST /v2/checkout` p95 latency under **400 ms**.
