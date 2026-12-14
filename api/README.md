# Local Flask API

The API uses Python 3.13, Flask and SQLite. Open PowerShell in the repository root and run:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\api\requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s .\api -v
.\.venv\Scripts\python.exe .\api\app.py
```

Keep the last window open. This starts a local development server at `http://127.0.0.1:8000`. It creates `api/data/requests.sqlite3` on first run. Stop it with Ctrl+C. The server is for local use, not deployment. Use another PowerShell window for the following example. Choose a future date if needed:

```powershell
$body = @{
  submission_key = 'example-request-001'
  pickup_postcode = '10115'
  delivery_postcode = '20095'
  collection_date = '2030-05-20'
  weight_kg = 100
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/requests' -ContentType 'application/json' -Body $body
```

The first request returns HTTP 201, status `quoted`, a reference, and a demonstration price of EUR 100.00. Repeating the unchanged request returns HTTP 200, `replayed: true`, and the same reference. Change the weight while retaining the key and a valid payload: HTTP 409. Use a new unique key for a new enquiry. Invalid fields return HTTP 400. A new request cannot use a past date; an unchanged retry of an existing request still works after its collection date passes.

Inspect stored records from the project root with Python's built-in SQLite command (do not include real data):

```powershell
.\.venv\Scripts\python.exe -m sqlite3 .\api\data\requests.sqlite3 "SELECT reference, submission_key, status, price_eur, created_at, input_json FROM requests;"
```

`GET /health` checks whether the API responds. `GET /requests/<reference>` retrieves a saved request. API logs show events and references; rejected input is not stored as a request. An intentional simulated database failure in the test suite emits a traceback while the test checks that an error response and subsequent recovery work.

Dependencies are pinned in `requirements.txt`. The tests and a local HTTP check passed in the development environment; see [verification](../VERIFICATION.md). [Python's SQLite documentation](https://docs.python.org/3/library/sqlite3.html) explains the local database module.
