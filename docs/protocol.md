# Protocol

What an app does to receive notifications through this plugin. Protocol version 1.

All routes below are under `/api/plugins/talaria-notify/` on the Hermes dashboard or Webapp, behind its sign-in. A `404` on the status route means the plugin is not installed.

`{agent}` is the Hermes profile's name (`default` for the default profile). It is not called `profile`: Hermes hands a request with a parameter of that name to that profile's own copy of a plugin.

`{device_id}` is chosen by the app, 8 to 64 characters of `A-Z a-z 0-9 _ -`, stable for one installation of the app on one Hermes.

## Routes

### `GET agents/{agent}/status`

```json
{
  "protocol": 1,
  "version": "0.1.0",
  "relay": {"listening": true, "version": "0.1.0", "restart_needed": false},
  "relay_url": "http://127.0.0.1:8377/p/default",
  "allow_http_endpoints": false,
  "devices": [
    {"id": "…", "host": "ntfy.sh", "registered_at": 1796800000, "kinds": null,
     "last": {"at": 1796800100, "ok": true, "reason": "HTTP 201", "host": "ntfy.sh", "retrying": false, "removed": false}}
  ]
}
```

`last` is the latest push to that device since the relay started, or `null`. `restart_needed` is true after an update until the dashboard or gateway restarts.

### `PUT agents/{agent}/devices/{device_id}`

Body: `{"endpoint": "<UnifiedPush endpoint>", "p256dh": "<base64url>", "auth": "<base64url>"}`, and optionally `"kinds": ["delivery", "approval"]` to receive only those kinds.

Answers `{"devices": <count>, "relay_url": "…"}`. `400` names the rule that was broken, never the value. Sending it again replaces the registration, which is what to do when the distributor gives a new endpoint.

### `DELETE agents/{agent}/devices/{device_id}`

Answers `{"devices": <remaining>}`.

### `POST agents/{agent}/devices/{device_id}/test`

Sends one test message to that device. Answers `{"sent": true, "reason": "HTTP 201", "host": "ntfy.sh", "removed": false}`.

## Turning notifications on

1. Register with the distributor; it gives the endpoint and the Web Push keys.
2. `GET …/status` for each profile; stop when it is `404`.
3. `PUT` the device for each profile.
4. Pair each profile with the Hermes Mobile plugin: `POST /api/plugins/hermes-mobile-app-connector/pair?profile=<name>` with `{"relay_url": "<relay_url from status>"}` and no install key. Keep the `install_id` and `preview_key` it returns. A second device pairing the same profile gets the same keys.

## Turning them off

1. `DELETE` the device for each profile.
2. Where the answer says `"devices": 0`, also `DELETE /api/plugins/hermes-mobile-app-connector/pair?profile=<name>`.

## What arrives

A Web Push message (`aes128gcm`, RFC 8291) for the device's keys. Decrypted, it is a JSON object in one of three forms. Accept all of them.

**As the Hermes Mobile plugin sent it.** `kind` (`reply`, `delivery`, `approval`, `clarify`, `input`, `sudo`, `secret`, `turn_error`, `credits`, `system`), `hermes.session_id`, and `hermes.sealed.data`: base64, the first 12 bytes a nonce, the rest AES-256-GCM under the `preview_key`, with `hermes-preview-v1:` followed by the profile's `install_id` as associated data. The opened preview has `title`, `subtitle`, `body` and `hermes` (`profile`, `source`, `session_id`, `kind`).

**Open.** The same fields as the opened preview at the top level, with no `sealed` part. Not sent today; a later version of this plugin may send it.

**Trimmed.** `{"kind": …, "trimmed": true, "hermes": {"session_id": …}}` when the message did not fit one push. Fetch the content from Hermes.

A test message has `"kind": "test"` and `"talaria": {"test": true}`.
