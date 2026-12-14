import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from app import create_app


class TransportApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.sqlite3"
        self.app = create_app(self.db_path)
        self.client = self.app.test_client()
        self.good = {
            "submission_key": "test-key-0001", "pickup_postcode": "01234",
            "delivery_postcode": "10115", "collection_date": (date.today() + timedelta(days=2)).isoformat(),
            "weight_kg": 100,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, payload):
        return self.client.post("/requests", json=payload)

    def count(self):
        with closing(sqlite3.connect(self.db_path)) as db, db:
            return db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]

    def test_new_request_is_persisted_with_a_traceable_reference_and_demo_price(self):
        response = self.post(self.good)
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertTrue(body["ok"])
        self.assertFalse(body["replayed"])
        self.assertEqual(body["request"]["price_eur"], "100.00")
        self.assertEqual(body["request"]["status"], "quoted")
        self.assertIn("Demonstration only", body["request"]["pricing_note"])
        self.assertEqual(body["request"]["pickup_postcode"], "01234")
        found = self.client.get("/requests/" + body["request"]["reference"])
        self.assertEqual(found.status_code, 200)
        self.assertEqual(found.get_json()["request"], body["request"])
        self.assertEqual(self.count(), 1)

    def test_same_key_and_equivalent_data_replays_without_another_row(self):
        first = self.post(self.good)
        replay = self.post({**self.good, "weight_kg": 100.0})
        self.assertEqual(replay.status_code, 200)
        self.assertTrue(replay.get_json()["replayed"])
        self.assertEqual(first.get_json()["request"], replay.get_json()["request"])
        self.assertEqual(self.count(), 1)

    def test_simultaneous_submissions_use_one_record(self):
        def submit():
            with self.app.test_client() as client:
                result = client.post("/requests", json=self.good)
                return result.status_code, result.get_json()["request"]["reference"]
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: submit(), range(2)))
        self.assertEqual(sorted(code for code, _ in results), [200, 201])
        self.assertEqual(results[0][1], results[1][1])
        self.assertEqual(self.count(), 1)

    def test_same_key_with_changed_payload_conflicts_without_mutating_row(self):
        first = self.post(self.good).get_json()
        conflict = self.post({**self.good, "weight_kg": 101})
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.get_json()["error"]["code"], "idempotency_conflict")
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.client.get("/requests/" + first["request"]["reference"]).get_json()["request"], first["request"])

    def test_replay_remains_available_after_collection_date_passes(self):
        first = self.post(self.good)
        future = date.today() + timedelta(days=3)
        class LaterDate(date):
            @classmethod
            def today(cls):
                return future
        with patch("app.date", LaterDate):
            replay = self.post(self.good)
            new = self.post({**self.good, "submission_key": "another-key"})
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.get_json()["request"], first.get_json()["request"])
        self.assertEqual(new.status_code, 400)
        self.assertIn("collection_date", new.get_json()["error"]["fields"])
        self.assertEqual(self.count(), 1)

    def test_invalid_or_missing_fields_do_not_create_a_row(self):
        for field, invalid in [("pickup_postcode", "1234"), ("delivery_postcode", 10115),
                               ("collection_date", "2020-01-01"), ("weight_kg", -1),
                               ("weight_kg", True), ("weight_kg", 1.234), ("submission_key", "x")]:
            with self.subTest(field=field, invalid=invalid):
                response = self.post({**self.good, field: invalid})
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.get_json()["error"]["fields"])
        missing = dict(self.good)
        del missing["weight_kg"]
        self.assertEqual(self.post(missing).status_code, 400)
        self.assertEqual(self.post({**self.good, "extra": "unexpected"}).status_code, 400)
        self.assertEqual(self.count(), 0)

    def test_storage_failure_is_visible_and_retry_can_recover(self):
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.execute("ALTER TABLE requests RENAME TO unavailable_requests")
        failed = self.post(self.good)
        self.assertEqual(failed.status_code, 500)
        self.assertEqual(failed.get_json()["error"]["code"], "storage_unavailable")
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.execute("ALTER TABLE unavailable_requests RENAME TO requests")
        recovered = self.post(self.good)
        self.assertEqual(recovered.status_code, 201)
        self.assertEqual(self.count(), 1)

    def test_malformed_json_and_missing_reference(self):
        bad = self.client.post("/requests", data="{", content_type="application/json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.client.get("/requests/not-a-reference").status_code, 404)
        self.assertEqual(self.count(), 0)


if __name__ == "__main__":
    unittest.main()
