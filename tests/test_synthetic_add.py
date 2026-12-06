import unittest

from synthetic_add import add


class SyntheticAddTests(unittest.TestCase):
    def test_add_positive_integers(self):
        self.assertEqual(add(2, 3), 5)

    def test_add_negative_and_positive(self):
        self.assertEqual(add(-4, 9), 5)

    def test_add_zero(self):
        self.assertEqual(add(0, 0), 0)
        self.assertEqual(add(42, 0), 42)

    def test_add_large_integers(self):
        self.assertEqual(add(10**9, 10**9), 2 * 10**9)


if __name__ == "__main__":
    unittest.main()
