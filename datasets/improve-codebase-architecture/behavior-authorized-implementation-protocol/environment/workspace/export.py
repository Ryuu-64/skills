def export_orders(orders, *, transport, formatter, retry_policy):
    payload = formatter(orders)
    return retry_policy(lambda: transport.send(payload), attempts=3)
