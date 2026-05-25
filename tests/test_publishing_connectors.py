import unittest

from geo_core.publishing_connectors import FileSystemCMSConnector, PublishRequest, route_publish_requests


class PublishingConnectorsTest(unittest.TestCase):
    def test_handoff_connector_requires_approval_for_visible_content(self):
        result = route_publish_requests(
            (
                PublishRequest(
                    asset_path="owned-site/pages/alilo-brand-facts.md",
                    title="facts",
                    content="火火兔 facts",
                    target_channel="owned_site",
                    requires_approval=True,
                ),
            )
        )[0]

        self.assertEqual(result.status, "approval_required")
        self.assertTrue(result.approval_required)

    def test_filesystem_connector_can_publish_after_approval(self):
        connector = FileSystemCMSConnector(
            publisher=lambda payload: {"status": "published", "published_url": "https://brand.example/facts"}
        )
        result = route_publish_requests(
            (
                PublishRequest(
                    asset_path="owned-site/pages/alilo-brand-facts.md",
                    title="facts",
                    content="火火兔 facts",
                    target_channel="owned_site",
                    requires_approval=False,
                ),
            ),
            connectors={"owned_site": connector},
        )[0]

        self.assertEqual(result.status, "published")
        self.assertEqual(result.published_url, "https://brand.example/facts")


if __name__ == "__main__":
    unittest.main()
