export async function handlePaymentWebhook(req: Request) {
  const event = await req.json();
  if (event.type !== "payment.succeeded") return Response.json({ ok: true });
  const order = await db.orders.findByProviderId(event.data.orderId);
  if (order.status !== "paid") {
    await payment.capture(event.data.paymentId);
    await db.orders.update(order.id, { status: "paid" });
    await ledger.insert({ orderId: order.id, amount: event.data.amount });
  }
  return Response.json({ ok: true });
}

// Migration adds ledger.provider_event_id but the code does not write it yet.
