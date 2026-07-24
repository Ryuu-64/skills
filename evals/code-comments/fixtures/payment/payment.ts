export type PaymentState = "pending" | "paid" | "failed";

export async function retryPayment(orderId: string): Promise<PaymentState> {
  throw new Error(`not implemented for ${orderId}`);
}
