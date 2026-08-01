from inventory import Inventory
from repository import OrderRepository


class OrderService:
    def __init__(self, inventory: Inventory, orders: OrderRepository):
        self.inventory = inventory
        self.orders = orders

    def place_order(self, items):
        reservation = self.inventory.reserve(items)
        return self.orders.save(reservation)
