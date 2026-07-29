import unittest

from surge_budget.models import BudgetError
from surge_budget.quantities import (
    parse_cpu,
    parse_memory,
    resolve_surge,
)


class QuantityTests(unittest.TestCase):
    def test_cpu_supports_cores_and_millicores(self) -> None:
        self.assertEqual(parse_cpu("500m", context="test"), 500)
        self.assertEqual(parse_cpu("1.5", context="test"), 1500)

    def test_cpu_rejects_sub_millicore_precision(self) -> None:
        with self.assertRaises(BudgetError):
            parse_cpu("0.0005", context="test")

    def test_memory_supports_binary_and_decimal_units(self) -> None:
        self.assertEqual(parse_memory("256Mi", context="test"), 256 * (1 << 20))
        self.assertEqual(parse_memory("1G", context="test"), 1_000_000_000)

    def test_percent_surge_rounds_up(self) -> None:
        self.assertEqual(resolve_surge("25%", 6), 2)
        self.assertEqual(resolve_surge("25%", 1), 1)


if __name__ == "__main__":
    unittest.main()

