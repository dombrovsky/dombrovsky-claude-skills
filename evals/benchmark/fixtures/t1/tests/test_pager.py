import unittest
from pager import page, page_count
class T(unittest.TestCase):
    def test_partial(self): self.assertEqual(page_count(11, 5), 3)
    def test_page(self): self.assertEqual(page([1,2,3], 2, 2), [3])
