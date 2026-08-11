export async function checkout(req: Request) {
  const body = await req.json();
  return payment.charge(body.cartId, body.paymentMethodId);
}
