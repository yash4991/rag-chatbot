---
doc_id: HB-010
title: Notification Service
department: Engineering
acl_groups: [engineering]
updated_at: 2025-11-27
owner: Customer Comms Team
---
# Notification Service

notification-service sends transactional emails and SMS messages (order confirmations, shipping updates, password resets). It does not send marketing messages.

- **Repository:** `quillfield/notification-service` (Node.js 22, TypeScript)
- **Owner:** Customer Comms Team (#team-comms)

## How it works

1. The service consumes events from Kafka (`order.created`, `order.fulfilled`, `user.password_reset_requested`).
2. It renders a template from the template store, in the customer's language.
3. It sends email through the email provider and SMS through the SMS provider.

## Delivery rules

- Password-reset emails must be sent within **60 seconds**; they skip the normal queue.
- Failed sends are retried 5 times over 2 hours, then moved to the dead-letter topic `notification.failed`.
- SMS is only sent between 08:00 and 21:00 in the customer's time zone, except security messages.

## Templates

Templates live in `templates/` in the repository and need a review from Customer Comms before merging. Every template must have English and German versions.

## Personal data

Message bodies are not logged. Delivery logs keep the recipient address for **30 days**, then it is removed.
