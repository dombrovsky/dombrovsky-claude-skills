from store import Store


class Api:
    """handle(method, path, params) -> (status, body)"""
    def __init__(self, store=None):
        self.store = store or Store()

    def handle(self, method, path, params=None):
        params = params or {}
        if path != "/orders":
            return 404, {"error": "not found"}
        if method == "GET":
            return 200, {"orders": self.store.list()}
        if method == "POST":
            return 201, self.store.add(params["customer"], params["amount"])
        return 405, {"error": "method not allowed"}
