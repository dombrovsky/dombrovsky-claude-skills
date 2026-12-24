import unittest
from schedule import parse_field
class T(unittest.TestCase):
    def test_star(self): self.assertEqual(parse_field("*", 0, 3), {0,1,2,3})
    def test_num(self): self.assertEqual(parse_field("2", 0, 3), {2})
