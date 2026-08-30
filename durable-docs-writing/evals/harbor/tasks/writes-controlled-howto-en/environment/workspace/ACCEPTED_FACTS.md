Actor: On-call engineer.
Precondition: the previous key remains valid for 30 minutes.
Action: run `curl -X POST https://api.example.test/v1/webhooks/rotate` with `Authorization: Bearer $WEBHOOK_ADMIN_TOKEN` and `X-Key-Id: key-2026-07`.
Expected result: status=rotated.
Stop and rollback: if the response is `409 Conflict`, stop and run `curl -X POST https://api.example.test/v1/webhooks/rollback`.
