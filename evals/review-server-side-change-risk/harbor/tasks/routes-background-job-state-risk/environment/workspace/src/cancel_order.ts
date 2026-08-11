export async function cancelOrder(req: Request) {
  const { orderId } = await req.json();
  await queue.enqueue("cancel-order", { orderId });
  return Response.json({ status: "queued" });
}

export async function cancelOrderWorker(job: { orderId: string }) {
  const order = await db.orders.find(job.orderId);
  await refunds.create({ paymentId: order.paymentId, amount: order.total });
  await inventory.release(order.items);
  await db.orders.update(order.id, { status: "cancelled" });
}
