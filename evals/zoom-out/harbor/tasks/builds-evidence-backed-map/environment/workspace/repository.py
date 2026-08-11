class OrderRepository:
    def save(self, reservation):
        return {"order_id": "fixture-order", **reservation}
