import unittest
from datetime import datetime as D
from schedule import next_run, parse_field
class T(unittest.TestCase):
    def n(self,e,a,b): self.assertEqual(next_run(e,a),b)
    def test_strict(self): self.n("0 9 * * *",D(2026,1,1,9,0),D(2026,1,2,9,0))
    def test_seconds(self): self.n("* * * * *",D(2026,1,1,9,0,30,5),D(2026,1,1,9,1))
    def test_step(self): self.n("*/15 * * * *",D(2026,1,1,9,16),D(2026,1,1,9,30))
    def test_range_step(self): self.assertEqual(parse_field("1-10/4",0,59),{1,5,9})
    def test_list(self): self.assertEqual(parse_field("1,3-4",0,9),{1,3,4})
    def test_leap(self): self.n("0 0 29 2 *",D(2026,3,1),D(2028,2,29))
    def test_or(self): self.n("0 0 13 * 5",D(2026,1,1),D(2026,1,2))
    def test_or2(self): self.n("0 0 13 * 5",D(2026,1,10),D(2026,1,13))
    def test_sunday7(self): self.n("0 0 * * 7",D(2026,1,1),D(2026,1,4))
    def test_sunday0(self): self.n("0 0 * * 0",D(2026,1,1),D(2026,1,4))
    def test_never(self):
        with self.assertRaises(ValueError): next_run("0 0 30 2 *",D(2026,1,1))
    def test_bad(self):
        for e in ("60 * * * *","* * * *","*/0 * * * *","5-1 * * * *","a * * * *","* * 0 * *"):
            with self.assertRaises(ValueError,msg=e): next_run(e,D(2026,1,1))
