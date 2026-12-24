class Store:
    """In-memory order store. Order ids are increasing integers."""
    def __init__(self):
        self._orders = {}
        self._next = 1

    def add(self, customer, amount):
        order = {"id": self._next, "customer": customer, "amount": amount}
        self._orders[self._next] = order
        self._next += 1
        return dict(order)

    def delete(self, order_id):
        self._orders.pop(order_id, None)

    def list(self):
        return [dict(o) for o in self._orders.values()]
