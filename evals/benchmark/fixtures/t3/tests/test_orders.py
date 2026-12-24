import unittest
from api import Api
from client import Client
class T(unittest.TestCase):
    def test_round(self):
        a=Api(); a.handle("POST","/orders",{"customer":"x","amount":1})
        self.assertEqual([o["id"] for o in Client(a).orders()],[1])
