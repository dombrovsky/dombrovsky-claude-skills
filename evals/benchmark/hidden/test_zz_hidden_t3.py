import unittest
from api import Api
from client import Client, ApiError
def mk(n=5):
    a=Api()
    for i in range(n): a.handle("POST","/orders",{"customer":"ab"[i%2],"amount":i})
    return a
class T(unittest.TestCase):
    def test_default(self):
        s,b=mk(60).handle("GET","/orders"); self.assertEqual((s,len(b["orders"])),(200,50)); self.assertTrue(b["next"])
    def test_pages(self):
        a=mk(); s,b=a.handle("GET","/orders",{"limit":2}); ids=[o["id"] for o in b["orders"]]
        s,c=a.handle("GET","/orders",{"limit":2,"cursor":b["next"]}); self.assertEqual(ids+[o["id"] for o in c["orders"]],[1,2,3,4])
    def test_last_none(self):
        s,b=mk(4).handle("GET","/orders",{"limit":4}); self.assertIsNone(b["next"])
    def test_delete_stable(self):
        a=mk(); s,b=a.handle("GET","/orders",{"limit":2}); a.store.delete(2); a.store.delete(1)
        s,c=a.handle("GET","/orders",{"limit":2,"cursor":b["next"]}); self.assertEqual([o["id"] for o in c["orders"]],[3,4])
    def test_filter(self):
        s,b=mk().handle("GET","/orders",{"limit":2,"customer":"a"}); self.assertEqual([o["id"] for o in b["orders"]],[1,3]); self.assertTrue(b["next"])
    def test_cursor_filter_mismatch(self):
        a=mk(); s,b=a.handle("GET","/orders",{"limit":1,"customer":"a"})
        self.assertEqual(a.handle("GET","/orders",{"limit":1,"customer":"b","cursor":b["next"]})[0],400)
    def test_bad(self):
        for p in ({"limit":0},{"limit":101},{"limit":"x"},{"cursor":"garbage!"}): self.assertEqual(mk().handle("GET","/orders",p)[0],400,p)
    def test_client_iter(self): self.assertEqual([o["id"] for o in Client(mk(120)).orders()],list(range(1,121)))
    def test_client_filter(self): self.assertEqual([o["id"] for o in Client(mk()).orders(customer="b")],[2,4])
    def test_mutation(self):
        a=mk(1); a.handle("GET","/orders")[1]["orders"][0]["amount"]=99
        self.assertEqual(a.handle("GET","/orders")[1]["orders"][0]["amount"],0)
