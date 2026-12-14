# Standalone browser form

This alternative local form uses the same n8n workflow, API and database as the WordPress form. With Flask running on port 8000 and the n8n workflow published on port 5678, run the following from the repository root:

```powershell
.\.venv\Scripts\python.exe .\browser-demo\app.py
```

Open `http://127.0.0.1:8082` and click **Fill sample → Submit request**. Submitting the unchanged form retains the same key. Select **New request** to start a new submission. See the [verification record](../VERIFICATION.md) for the observed outage and recovery behavior.
