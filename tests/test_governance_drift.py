import unittest

from governance.drift_monitor import CapabilitySpec, assess_plan_coverage


class GovernanceDriftTest(unittest.TestCase):
    def test_reports_missing_and_partial_capabilities(self):
        registry = {
            "feature_contracts": [{"feature_id": "implemented_feature"}],
            "implementation_contracts": [
                {"feature_id": "implemented_feature", "implementation_status": "implemented"}
            ],
        }
        specs = (
            CapabilitySpec(
                "done",
                "Done capability",
                "1",
                ("implemented_feature",),
                ("governance/check_governance.py",),
                ("tests/test_governance_drift.py",),
            ),
            CapabilitySpec(
                "missing",
                "Missing capability",
                "2",
                ("missing_feature",),
                ("geo_core/not_here.py",),
                ("tests/test_not_here.py",),
            ),
            CapabilitySpec(
                "partial",
                "Partial capability",
                "3",
                ("implemented_feature", "missing_feature"),
                ("governance/check_governance.py", "geo_core/not_here.py"),
                ("tests/test_governance_drift.py", "tests/test_not_here.py"),
            ),
        )

        report = assess_plan_coverage(registry, capability_specs=specs)
        statuses = {item.capability_id: item.status for item in report.capabilities}

        self.assertEqual(report.status, "attention_required")
        self.assertEqual(statuses["done"], "implemented")
        self.assertEqual(statuses["missing"], "missing")
        self.assertEqual(statuses["partial"], "partial")
        self.assertLess(report.coverage_ratio, 1.0)
        self.assertTrue(report.recommendations)

    def test_external_dependency_is_marked_blocked_not_missing(self):
        registry = {"feature_contracts": [], "implementation_contracts": []}
        specs = (
            CapabilitySpec(
                "live_sampling",
                "Live sampling",
                "10",
                ("provider_adapter_layer",),
                ("geo_core/provider_adapters.py",),
                ("tests/test_provider_adapters.py",),
                external_dependency=True,
            ),
        )

        report = assess_plan_coverage(registry, capability_specs=specs)

        self.assertEqual(report.capabilities[0].status, "blocked_external")
        self.assertEqual(report.blocked_external_count, 1)
        self.assertEqual(report.missing_count, 0)


if __name__ == "__main__":
    unittest.main()
