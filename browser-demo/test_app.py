import unittest
from unittest.mock import patch

from app import app


class BrowserFormTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.fields = {'submission_key': 'form-12345678', 'pickup_postcode': '10115',
                       'delivery_postcode': '20095', 'collection_date': '2030-05-20', 'weight_kg': '100'}

    def post_result(self, status, body):
        with patch('app.send_webhook', return_value=(status, body)) as send:
            response = self.client.post('/', data=self.fields)
            send.assert_called_once_with(self.fields)
            return response.get_data(as_text=True)

    def test_fresh_page_and_success_keep_key_and_values(self):
        page = self.client.get('/').get_data(as_text=True)
        self.assertIn('name="submission_key" value="form-', page)
        html = self.post_result(201, {'ok': True, 'replayed': False, 'request':
                                      {'reference': 'TR-TEST', 'status': 'quoted', 'price_eur': '100.00'}})
        self.assertIn('Request recorded', html)
        self.assertIn('TR-TEST', html)
        self.assertIn('value="form-12345678"', html)
        self.assertIn('value="100"', html)

    def test_replay_and_conflict(self):
        html = self.post_result(200, {'ok': True, 'replayed': True, 'request':
                                      {'reference': 'TR-TEST', 'status': 'quoted', 'price_eur': '100.00'}})
        self.assertIn('Existing request found', html)
        html = self.post_result(409, {'ok': False, 'error': {'code': 'idempotency_conflict'}})
        self.assertIn('Request not confirmed', html)
        self.assertIn('different details', html)
        self.assertIn('value="form-12345678"', html)

    def test_validation_is_escaped_and_unavailable_is_not_success(self):
        html = self.post_result(400, {'ok': False, 'error': {'code': 'validation_error',
                                       'fields': {'weight_kg': '<bad input>'}}})
        self.assertIn('&lt;bad input&gt;', html)
        self.assertNotIn('<bad input>', html)
        html = self.post_result(503, {'ok': False, 'error': {'code': 'api_unavailable'}})
        self.assertIn('API is unavailable', html)
        self.assertNotIn('Request recorded', html)
        self.assertIn('value="form-12345678"', html)

    def test_unexpected_success_and_connection_failure_are_unconfirmed(self):
        for status, body in [(200, {'ok': True}), (None, None),
                             (500, {'ok': True, 'request': {'reference': 'X', 'status': 'quoted', 'price_eur': '1'}})]:
            html = self.post_result(status, body)
            self.assertIn('Request not confirmed', html)
            self.assertNotIn('Request recorded', html)


if __name__ == '__main__':
    unittest.main()
