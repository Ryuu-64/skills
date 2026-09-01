from export import export_orders
from formatting import format_csv
from retry import retry


def handle_export(orders, transport):
    return export_orders(
        orders,
        transport=transport,
        formatter=format_csv,
        retry_policy=retry,
    )
