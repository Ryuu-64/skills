# Payments Service

## Setup

Install dependencies with `npm install`, copy `.env.example` to `.env`, run
`npm run migrate`, then start the local worker with `npm run worker`.

## Architecture

The service accepts payment intents, reserves inventory through the catalog
adapter, writes ledger entries, and emits settlement events. We use an outbox
because settlement retries must survive process restarts.

## Production Deployment Procedure

1. Confirm settlement queues are drained.
2. Pause partner webhooks in the admin console.
3. Run `npm run migrate -- --target production`.
4. Deploy the worker and API together.
5. Watch the settlement lag dashboard for 30 minutes.
6. If lag exceeds 10 minutes, roll back both services and replay the outbox.

## API Reference

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/payment-intents` | POST | Create an intent. |
| `/payment-intents/{id}` | GET | Read intent status. |
| `/settlements/{id}` | POST | Retry settlement. |

| Event | Producer | Consumer |
| --- | --- | --- |
| `payment.authorized` | API | Ledger worker |
| `settlement.failed` | Worker | Alerting |

The facts are current, but this README is now the only place users can find
setup, architecture rationale, operational recovery, and API tables.
