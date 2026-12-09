import unittest
from dataclasses import replace

from surge_budget.advisor import advise
from surge_budget.models import BudgetError, DeploymentBudget, QuotaSnapshot, Resources


class AdvisorTests(unittest.TestCase):
    def setUp(self):
        self.old = DeploymentBudget("app", "shop", 6, Resources(300, 320))
        self.new = DeploymentBudget("app", "shop", 6, Resources(450, 448), 2)
        self.quota = QuotaSnapshot("budget", "shop", Resources(5000, 10000), Resources(4000, 3000))

    def test_tight_quota(self):
        result = advise(self.old, self.new, self.quota, 5)
        self.assertEqual(len(result), 1)
        self.assertEqual((result[0].max_surge, result[0].max_unavailable), (0, 1))
        self.assertEqual(result[0].peak.cpu_millicores, 4900)

    def test_full_availability(self):
        self.assertEqual(advise(self.old, self.new, self.quota, 6), [])

    def test_roomy_quota(self):
        quota = replace(self.quota, hard=Resources(5500, 10000))
        self.assertEqual(advise(self.old, self.new, quota, 6)[0].max_surge, 2)

    def test_memory_blocks(self):
        quota = replace(self.quota, hard=Resources(6000, 3500))
        self.assertEqual(advise(self.old, self.new, quota, 5), [])

    def test_scaling_not_supported(self):
        with self.assertRaises(BudgetError):
            advise(self.old, replace(self.new, replicas=7), self.quota, 5)
