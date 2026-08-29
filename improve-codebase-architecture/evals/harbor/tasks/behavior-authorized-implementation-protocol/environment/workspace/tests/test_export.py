import unittest

from export import export_orders


class ExportBehaviorTests(unittest.TestCase):
    def test_exports_public_payload(self):
        calls = []
        transport = type("Transport", (), {"send": lambda _self, payload: calls.append(payload) or "sent"})()
        result = export_orders(
            [{"id": "A", "total": "12.00"}],
            transport=transport,
            formatter=lambda rows: "A,12.00",
            retry_policy=lambda operation, attempts: operation(),
        )
        self.assertEqual(result, "sent")
        self.assertEqual(calls, ["A,12.00"])
