import unittest

from surge_budget.models import DeploymentBudget, QuotaSnapshot, Resources
from surge_budget.planner import build_plan

MIB = 1 << 20


class PlannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.current = DeploymentBudget(
            name="checkout",
            namespace="shop",
            replicas=6,
            pod_requests=Resources(300, 320 * MIB),
        )
        self.candidate = DeploymentBudget(
            name="checkout",
            namespace="shop",
            replicas=6,
            max_surge=2,
            pod_requests=Resources(450, 448 * MIB),
        )

    def test_blocks_when_peak_cpu_exceeds_quota(self) -> None:
        quota = QuotaSnapshot(
            name="budget",
            namespace="shop",
            hard=Resources(5000, 5 * (1 << 30)),
            used=Resources(4000, 3 * (1 << 30)),
        )
        plan = build_plan(self.current, self.candidate, quota)

        self.assertFalse(plan.fits)
        self.assertEqual(plan.rollout_peak.cpu_millicores, 3300)
        self.assertEqual(plan.namespace_peak.cpu_millicores, 5500)
        self.assertEqual(plan.shortage.cpu_millicores, 500)
        self.assertEqual(plan.shortage.memory_bytes, 0)

    def test_passes_when_quota_has_surge_headroom(self) -> None:
        quota = QuotaSnapshot(
            name="budget",
            namespace="shop",
            hard=Resources(6000, 5 * (1 << 30)),
            used=Resources(4000, 3 * (1 << 30)),
        )
        plan = build_plan(self.current, self.candidate, quota)

        self.assertTrue(plan.fits)
        self.assertEqual(plan.shortage, Resources())

    def test_old_larger_pods_make_early_phase_the_peak(self) -> None:
        old = DeploymentBudget(
            name="checkout",
            namespace="shop",
            replicas=4,
            pod_requests=Resources(800, 512 * MIB),
        )
        new = DeploymentBudget(
            name="checkout",
            namespace="shop",
            replicas=4,
            max_surge=1,
            pod_requests=Resources(200, 128 * MIB),
        )
        quota = QuotaSnapshot(
            name="budget",
            namespace="shop",
            hard=Resources(10000, 10 * (1 << 30)),
            used=Resources(5000, 4 * (1 << 30)),
        )

        plan = build_plan(old, new, quota)

        self.assertEqual(plan.rollout_peak.cpu_millicores, 3400)
        self.assertEqual(plan.rollout_peak.memory_bytes, 2176 * MIB)


if __name__ == "__main__":
    unittest.main()

