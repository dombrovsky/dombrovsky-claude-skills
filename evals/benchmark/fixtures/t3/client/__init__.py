class ApiError(Exception):
    pass


class Client:
    def __init__(self, api):
        self.api = api

    def orders(self):
        status, body = self.api.handle("GET", "/orders")
        if status != 200:
            raise ApiError(body["error"])
        return body["orders"]
