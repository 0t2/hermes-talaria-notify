# Changelog

## Unreleased

- First version: the loopback relay behind the Hermes Mobile plugin, several devices per profile, Web Push encryption, retries, the sign-in gated routes and `hermes talaria-notify doctor`.
- README: the settings menu at the end of an install in a terminal, and how to use an ntfy server of your own inside a tailnet.
- README: a TL;DR for each part, a worked example of ntfy in Docker behind `tailscale serve`, and a prompt that lets your Hermes check your setup and recommend one.
- `doctor` says that its Webapp note does not apply when the phone uses the dashboard.
- `doctor` shows the Hermes Mobile plugin's version, fails when it is older than 2.x, notes when it is newer, and tells a plugin that is not installed apart from one that is only turned off.
- The relay refuses what the plugin itself sent, and a device cannot register the relay's own address as its endpoint: an endpoint that led back to the relay had each notification send itself again without end.
- The relay refuses requests made by a web page (an `Origin` header, or a `Host` that is not the relay's loopback address).
- `doctor` fails when the relay that answers is the `doctor` command itself, which is the case when the gateway is not running. It used to pass.
- The relay handles at most 16 requests at once (one more is answered `503`), drops a caller that stays silent for 10 seconds, and sends from one set of 8 threads instead of a new set for each notification.
- A device that answers late no longer turns the answer for the devices that were reached into a failure.
- A notification too long for one push is replaced by `{"kind": …, "trimmed": true}` and nothing else; the session and event ids are no longer copied out of the message.
- `devices.json` is written to disk before it replaces the old file. A damaged one is kept as `devices.json.corrupt` instead of being written over, and one that cannot be opened is left alone.
- At most 64 agents hold registrations.
- `docs/protocol.md`: an app believes only the sealed part of a message. The open form is gone, and the trimmed form and the test message are described as what they are: unsealed, and dropped by Talaria for Android.
