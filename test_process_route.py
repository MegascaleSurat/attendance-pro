import json
import unittest

from app import app


class ProcessRouteTests(unittest.TestCase):
    def test_process_invalid_payload_returns_json_error(self):
        client = app.test_client()
        response = client.post(
            '/process',
            data=json.dumps({"type": "scan", "mode": "IN"}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertFalse(payload['success'])
        self.assertIn('image', payload['message'].lower())


if __name__ == '__main__':
    unittest.main()
