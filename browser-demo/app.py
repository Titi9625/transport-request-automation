"""Optional local-only browser form forwarding to the existing n8n webhook."""
import json
import math
import urllib.error
import urllib.request
import uuid
from datetime import date, timedelta

from flask import Flask, render_template, request

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024
WEBHOOK = 'http://127.0.0.1:5678/webhook/transport-request'
FIELDS = ('submission_key', 'pickup_postcode', 'delivery_postcode', 'collection_date', 'weight_kg')


@app.get('/health')
def health():
    return {'service': 'transport-browser-demo'}


def send_webhook(fields):
    payload = dict(fields)
    try:
        weight = float(payload['weight_kg'])
        payload['weight_kg'] = weight if math.isfinite(weight) else None
    except (ValueError, OverflowError):
        payload['weight_kg'] = None
    req = urllib.request.Request(WEBHOOK, data=json.dumps(payload).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            return response.status, json.loads(response.read(65536))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read(65536))
        except (ValueError, UnicodeDecodeError):
            return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, UnicodeDecodeError):
        return None, None


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'GET':
        values = dict.fromkeys(FIELDS, '')
        values['submission_key'] = 'form-' + uuid.uuid4().hex
        return render_template('index.html', values=values, result=None,
                               tomorrow=(date.today() + timedelta(days=1)).isoformat())

    values = {field: request.form.get(field, '') for field in FIELDS}
    status, body = send_webhook(values)
    result = {'success': False, 'message': 'Request unconfirmed. Check that n8n and the API are running, then retry the same data and key.', 'fields': {}}
    if isinstance(body, dict):
        details = body.get('request')
        if (status in (200, 201) and body.get('ok') is True and isinstance(details, dict)
                and isinstance(details.get('reference'), str) and details['reference']
                and details.get('status') == 'quoted' and isinstance(details.get('price_eur'), str)):
            result = {'success': True, 'request': details, 'replayed': body.get('replayed') is True}
        elif body.get('ok') is False and isinstance(body.get('error'), dict):
            error = body['error']
            code = error.get('code')
            if status == 400 and code == 'validation_error':
                raw_fields = error.get('fields')
                result = {'success': False, 'message': 'Please correct the fields below. No request was confirmed.',
                          'fields': raw_fields if isinstance(raw_fields, dict) else {}}
            elif status == 409 and code == 'idempotency_conflict':
                result = {'success': False, 'message': 'This key was already used with different details. Restore the original details to retry, or start a new request.', 'fields': {}}
            elif status == 503:
                result = {'success': False, 'message': 'The API is unavailable. Your request is not confirmed; retry the same data and key after it is restored.', 'fields': {}}
    return render_template('index.html', values=values, result=result,
                           tomorrow=(date.today() + timedelta(days=1)).isoformat())


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=8082, debug=False)
