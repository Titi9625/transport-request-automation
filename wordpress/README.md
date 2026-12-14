# WordPress enquiry form

The plugin adds the `[transport_request_demo]` shortcode. WordPress posts the submitted fields to n8n on the same host and renders the result for the requester.

1. Start the API and publish the local [n8n workflow](../workflow/README.md).
2. Start a local WordPress site. The plugin was verified in WordPress Studio with WordPress 7.1.5. See the [WordPress Studio site guide](https://wordpress.studio/docs/sites/).
3. In WordPress Admin, select **Plugins → Add Plugin → Upload Plugin**. Upload `transport-request-demo-plugin.zip` from this folder and activate **Transport Request Demo**.
4. Create a page and add a **Shortcode** block containing `[transport_request_demo]`. Publish the page in the local WordPress editor and open it.
5. Click **Load sample enquiry**, then **Send request**. Submit the unchanged form a second time to see the same saved reference. Select **Start a new request** to generate a fresh submission key.

The default webhook is `http://127.0.0.1:5678/webhook/transport-request`. WordPress resolves this URL on the server. If WordPress runs in another environment, configure `TRANSPORT_DEMO_WEBHOOK_URL` in the local `wp-config.php` with a reachable address and keep the demo network private.
