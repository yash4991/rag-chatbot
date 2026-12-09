---
doc_id: HB-009
title: Inventory Service
department: Engineering
acl_groups: [engineering]
updated_at: 2026-01-19
owner: Fulfilment Team
---
# Inventory Service

inventory-service tracks stock levels per warehouse and reserves stock during checkout.

- **Repository:** `quillfield/inventory-service` (Python 3.12, FastAPI)
- **Owner:** Fulfilment Team (#team-fulfilment)
- **Data:** Postgres for stock levels; Redis for active reservations

## Reservations

- A reservation holds stock for **15 minutes** while the customer pays.
- Reservations are stored in Redis with a time-to-live; when they expire, the stock becomes available again.
- When orders-service publishes `order.created`, the reservation becomes a permanent stock decrement.

## Overselling protection

Stock is decremented with a single atomic SQL statement that fails if the result would be negative. If two customers race for the last item, one gets `QF-INV-3001` (insufficient stock).

## Stock sync

Warehouses send stock files every 10 minutes. A file older than 30 minutes raises the `InventorySyncStale` alert; the runbook is to check the SFTP inbox and re-run `qf inventory sync --warehouse <code>`.

## Local development

```bash
qf dev up inventory-service
```

Run tests with `uv run pytest`. Integration tests start Postgres and Redis with Testcontainers.
