适用条件：订单状态为 `pending`。
调用方：Client 发送 `POST /v1/orders/{order_id}/cancel`，并提供 `Idempotency-Key`。
预期结果：返回 `202 Accepted`。
失败边界：非 `pending` 返回 `409 Conflict` 和 `order_not_pending`；调用方停止重试。
