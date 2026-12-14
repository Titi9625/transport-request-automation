# Transport Request Automation

A local portfolio demo for a fictional logistics company. A WordPress form collects pickup and delivery postcodes, collection date, and shipment weight. n8n passes the enquiry to a Python API. The requester gets a reference and an explicitly fictional price, or a clear error.

**WordPress form → n8n webhook → Flask API → SQLite**

The API stores valid requests and calculates an invented price of **€50 + €0.50 per kg**. A 100 kg sample produces **€100.00**. Repeating the same submission key and details returns the original reference. Reusing the key with changed valid details returns a conflict. The API uses a unique key and a database transaction to prevent duplicate records.

![Transport enquiry form rendered in a local WordPress Studio site](screenshots/wordpress-enquiry-form.png)

## Run locally

1. **Start Flask.** Install Python 3.13 and run the commands below from the repository root in PowerShell. Leave this window running.

   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r .\api\requirements.txt
   .\.venv\Scripts\python.exe .\api\app.py
   ```

2. **Start n8n.** Use Node.js 24 and the [workflow setup](workflow/README.md) to start n8n 2.48.8, import `workflow/transport-request.json`, and publish it in the local editor.
3. **Open a form.** Set up the [WordPress plugin and shortcode](wordpress/README.md). For a browser demo without WordPress, [start the standalone form](browser-demo/README.md) against the same workflow.

All three services run locally. Use synthetic values. The quoted amount illustrates the workflow and has no commercial basis.

## Demo in one minute

Load the sample enquiry and submit it. Note the reference and the €100.00 demo price. Submit the same form again to show the reference is reused. Change the pickup postcode to `12` to show a validation error. Open n8n's **Executions** tab to see which branch returned each result.

## Tests and verification

Run the API and standalone form test suites separately from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s .\api -v
.\.venv\Scripts\python.exe -m unittest discover -s .\browser-demo -v
```

The [verification record](VERIFICATION.md) distinguishes automated tests from live WordPress, n8n, and SQLite checks. A live outage and recovery test used the standalone form through the published n8n workflow. The WordPress form itself was checked for a new request, an unchanged retry, and invalid input.
