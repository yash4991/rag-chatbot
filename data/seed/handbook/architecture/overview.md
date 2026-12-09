---
doc_id: HB-004
title: Platform Architecture Overview
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-18
owner: Architecture Group
---
# Platform Architecture Overview

Quillfield Commerce is the platform our customers use to run online shops. It is made of six core services running on Kubernetes in two regions: **us-east** (primary) and **eu-west** (EU customers' data stays in the EU).

## Services

| Service | Language | Data store | Owns |
| --- | --- | --- | --- |
| storefront | TypeScript (Angular) | none | Customer-facing web shop |
| auth-gateway | Go | Redis | Sign-in, tokens, rate limiting, routing |
| orders-service | Go | Postgres | Carts, checkout, orders |
| payments-service | Kotlin | Postgres | Payments, refunds, payouts |
| inventory-service | Python (FastAPI) | Postgres + Redis | Stock levels and reservations |
| notification-service | Node.js | none | Email and SMS messages |

## How a checkout works

1. The storefront calls `POST /v2/checkout` through the auth-gateway.
2. orders-service asks inventory-service to **reserve** stock (reservations hold for 15 minutes).
3. orders-service calls payments-service to authorise the payment.
4. On success, orders-service publishes `order.created` to Kafka.
5. notification-service consumes `order.created` and sends the confirmation email; inventory-service turns the reservation into a sale.

## Event bus

Services communicate asynchronously through **Kafka**. Topic names follow `<domain>.<event>` (for example `order.created`, `payment.refunded`). Events are versioned with a schema in the Schema Registry; breaking changes need a new topic version such as `order.created.v2`.

## Design principles

- Each service owns its data; no service reads another service's database.
- Synchronous calls are only used when the caller needs the answer immediately; everything else is an event.
- Every service is stateless and scales horizontally.
