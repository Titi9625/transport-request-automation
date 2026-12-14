"""Local transport-enquiry demonstration API; no external services required."""

import json
import logging
import os
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from flask import Flask, jsonify, request


PRICING_NOTE = "Demonstration only: invented pricing; not a real transport quotation."
EXPECTED_FIELDS = {"submission_key", "pickup_postcode", "delivery_postcode", "collection_date", "weight_kg"}


def validate(data):
    errors = {}
    if not isinstance(data, dict):
        return None, {"body": "A JSON object is required."}
    extra = set(data) - EXPECTED_FIELDS
    if extra:
        errors["body"] = "Unexpected fields: " + ", ".join(sorted(extra))
    key = data.get("submission_key")
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,100}", key):
        errors["submission_key"] = "Use 8–100 letters, digits, hyphens or underscores."
    normalized = {"submission_key": key}
    for field in ("pickup_postcode", "delivery_postcode"):
        value = data.get(field)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{5}", value):
            errors[field] = "Enter exactly five digits, including any leading zero."
        normalized[field] = value
    value = data.get("collection_date")
    try:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        date.fromisoformat(value)
    except ValueError:
        errors["collection_date"] = "Use a valid date in YYYY-MM-DD format."
    normalized["collection_date"] = value
    weight = data.get("weight_kg")
    try:
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            raise ValueError
        amount = Decimal(str(weight))
        if not amount.is_finite() or not (Decimal("0") < amount <= Decimal("25000")):
            raise ValueError
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError
        normalized["weight_kg"] = format(amount.quantize(Decimal("0.01")), ".2f")
    except (InvalidOperation, ValueError):
        errors["weight_kg"] = "Enter a number greater than 0 and at most 25000, with at most two decimal places."
    return (normalized if not errors else None), errors


def init_db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS requests (
            reference TEXT PRIMARY KEY,
            submission_key TEXT NOT NULL UNIQUE,
            input_json TEXT NOT NULL,
            status TEXT NOT NULL,
            price_eur TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")


def create_app(database_path=None):
    app = Flask(__name__)
    app.config["DATABASE_PATH"] = str(database_path or os.environ.get("DEMO_DB_PATH", Path(__file__).parent / "data" / "requests.sqlite3"))
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    init_db(app.config["DATABASE_PATH"])

    def envelope(row, replayed):
        reference, input_json, status, price, created_at = row
        fields = json.loads(input_json)
        return {"ok": True, "replayed": replayed, "request": {
            "reference": reference, "status": status, **fields,
            "price_eur": price, "pricing_note": PRICING_NOTE, "created_at": created_at,
        }}

    @app.get("/health")
    def health():
        return jsonify(ok=True, service="transport-demo-api")

    @app.post("/requests")
    def create_request():
        payload, errors = validate(request.get_json(silent=True))
        if errors:
            app.logger.info("event=validation_failed fields=%s", ",".join(sorted(errors)))
            return jsonify(ok=False, error={"code": "validation_error", "message": "Please correct the submitted fields.", "fields": errors}), 400
        key = payload.pop("submission_key")
        input_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        try:
            # IMMEDIATE serializes duplicate checks and inserts even for concurrent retries.
            with closing(sqlite3.connect(app.config["DATABASE_PATH"], timeout=10)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                existing = db.execute("SELECT reference,input_json,status,price_eur,created_at FROM requests WHERE submission_key=?", (key,)).fetchone()
                if existing:
                    if existing[1] != input_json:
                        app.logger.info("event=idempotency_conflict reference=%s", existing[0])
                        return jsonify(ok=False, error={"code": "idempotency_conflict", "message": "This submission key was already used for different information. Start a new submission."}), 409
                    app.logger.info("event=replayed reference=%s", existing[0])
                    return jsonify(envelope(existing, True)), 200
                if date.fromisoformat(payload["collection_date"]) < date.today():
                    app.logger.info("event=validation_failed fields=collection_date")
                    return jsonify(ok=False, error={"code": "validation_error", "message": "Please correct the submitted fields.", "fields": {"collection_date": "Choose today or a future date."}}), 400
                reference = "TR-" + uuid.uuid4().hex.upper()
                price = (Decimal("50.00") + Decimal(payload["weight_kg"]) * Decimal("0.50")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                created = datetime.now(timezone.utc).isoformat(timespec="seconds")
                row = (reference, input_json, "quoted", format(price, ".2f"), created)
                db.execute("INSERT INTO requests (reference,submission_key,input_json,status,price_eur,created_at) VALUES (?,?,?,?,?,?)", (reference, key, input_json, "quoted", format(price, ".2f"), created))
            app.logger.info("event=created reference=%s status=quoted", reference)
            return jsonify(envelope(row, False)), 201
        except sqlite3.Error:
            app.logger.exception("event=database_error")
            return jsonify(ok=False, error={"code": "storage_unavailable", "message": "The request could not be saved. Please retry with the same submission key."}), 500

    @app.get("/requests/<reference>")
    def get_request(reference):
        try:
            with closing(sqlite3.connect(app.config["DATABASE_PATH"], timeout=10)) as db, db:
                row = db.execute("SELECT reference,input_json,status,price_eur,created_at FROM requests WHERE reference=?", (reference,)).fetchone()
            if row is None:
                return jsonify(ok=False, error={"code": "not_found", "message": "Request reference not found."}), 404
            return jsonify(envelope(row, False))
        except sqlite3.Error:
            app.logger.exception("event=database_error")
            return jsonify(ok=False, error={"code": "storage_unavailable", "message": "The request could not be read."}), 500

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(ok=False, error={"code": "request_too_large", "message": "The request is too large."}), 413

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    create_app().run(host=os.environ.get("DEMO_API_HOST", "127.0.0.1"), port=8000, debug=False)
