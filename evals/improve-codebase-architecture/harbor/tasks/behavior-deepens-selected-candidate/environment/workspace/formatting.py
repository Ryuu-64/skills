def format_csv(orders):
    rows = ["id,total"]
    rows.extend(f"{order['id']},{order['total']}" for order in orders)
    return "\n".join(rows)
