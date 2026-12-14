# Verification

The project was tested locally on Windows with Python 3.13, Flask, SQLite, n8n 2.48.8, and WordPress 7.1.5 in WordPress Studio. The requests used synthetic data.

| Check | Observed result |
| --- | --- |
| Valid WordPress submission | n8n returned HTTP 201 and a reference. SQLite stored one enquiry. |
| Unchanged WordPress retry | n8n returned HTTP 200 and the original reference. SQLite still contained one row for that submission key. |
| Invalid WordPress postcode | The form showed a field error after n8n returned HTTP 400. The previously saved valid enquiry stayed unchanged. |
| Changed data with an existing key | The live n8n webhook returned HTTP 409. The saved request stayed unchanged. |
| API stops and recovers | A live request through the standalone form returned HTTP 503. Retrying with the same key after restart returned HTTP 201 and created one row. |

The automated API suite covers validation, replay, conflicts, concurrent submissions using the same key, and a simulated storage failure. The standalone form suite checks display and error handling with mocked webhook responses. See the test commands in the [README](README.md).

The API outage was exercised through the standalone form and the shared n8n workflow. A separate outage test from WordPress remains open.
