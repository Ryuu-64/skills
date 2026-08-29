from order_service import OrderService


def checkout(request, service: OrderService):
    return service.place_order(request.items)
