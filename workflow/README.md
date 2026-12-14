# Local n8n workflow

The import contains the webhook, Flask API call, response validation, and separate confirmation and failure branches. The published webhook uses `POST http://localhost:5678/webhook/transport-request`. The API listens at `http://127.0.0.1:8000` on the same host.

## Start and import

Open PowerShell in the repository root. Install Node.js 24 with npm, then run:

```powershell
$n8nData = New-Item -ItemType Directory -Force .\.local\n8n
$env:N8N_USER_FOLDER = $n8nData.FullName
$env:N8N_HOST = 'localhost'
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
npx.cmd --yes n8n@2.48.8
```

1. Keep that window running and open `http://localhost:5678`.
2. Create a local owner account if you are starting a fresh instance. Open a new workflow and choose **Import from File** from the editor menu. Select `workflow/transport-request.json`.
3. Save and click **Publish** in your local n8n editor to register the regular webhook. Start Flask using the [API instructions](../api/README.md).

The project was verified with n8n 2.48.8. The npm package is limited to the 2.x series. See the [official n8n npm setup guide](https://docs.n8n.io/hosting/installation/npm/).

## Send a synthetic request

```powershell
$payload = @{
  submission_key = [guid]::NewGuid().ToString()
  pickup_postcode = '10115'
  delivery_postcode = '20095'
  collection_date = (Get-Date).AddDays(1).ToString('yyyy-MM-dd')
  weight_kg = 100
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri 'http://localhost:5678/webhook/transport-request' `
  -ContentType 'application/json' -Body $payload
```

Repeat only the `Invoke-RestMethod` command to retain the same submission key. The first call should return a new reference and the next should return the same reference with `replayed: true`. Inspect the runs in **Executions**.

For an editor-only test, arm **Listen for test event** and use `/webhook-test/transport-request`. Each test call needs a fresh listener. See the [n8n webhook guide](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/).
