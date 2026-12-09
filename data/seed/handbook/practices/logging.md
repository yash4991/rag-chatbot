---
doc_id: HB-018
title: Logging Standards
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-27
owner: SRE
---
# Logging Standards

## Format

All services log **structured JSON** to stdout, one event per line. The log shipper sends logs to the central log store.

Required fields:

| Field | Example |
| --- | --- |
| `timestamp` | `2026-02-27T09:14:03.120Z` |
| `level` | `info`, `warn`, `error` |
| `service` | `orders-service` |
| `message` | `order paid` |
| `request_id` | `req_8f2c1a` |
| `trace_id` | OpenTelemetry trace ID |

## Levels

- `error`: something failed and needs attention. Every `error` log should be actionable.
- `warn`: something unexpected that the service recovered from.
- `info`: important business events (order created, refund issued).
- `debug`: disabled in production by default; enable per service for up to 1 hour with `qf logs debug <service> --for 1h`.

## Personal data

Never log personal data: no email addresses, phone numbers, names, addresses, card details, passwords or tokens. Log IDs instead (`usr_...`, `ord_...`). The log pipeline masks anything that looks like an email or card number, but this is a safety net, not permission.

## Retention

Logs are searchable for **30 days**, then archived for **1 year** and deleted. Security audit logs are kept for 7 years in a separate store.
