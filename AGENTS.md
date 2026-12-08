# Rules for agents

This plugin runs inside other people's Hermes. Keep it small enough to review in one sitting.

## Must stay true

- **Nothing here may stop Hermes from starting or block it.** `register()` catches everything. Network calls have a timeout and never run on Hermes' event loop.
- **Loopback only.** The relay binds `127.0.0.1`. No setting may change the address.
- **The relay answers `/p/…` only with the token.** `store.relay_token()` is part of `relay_url`; any other path under `/p/` is `404`, with no older form kept beside it. The token counts as a key: it appears in `relay_url` behind the sign-in and nowhere else, not in the relay's `/status`, `doctor` or a log. It is made once under the store's lock and compared in constant time.
- **The relay refuses a browser and itself.** No request with an `Origin` or a foreign `Host`, and none whose `User-Agent` is the one `delivery.send` puts on what it sends: tests check both.
- **No endpoint, key or message text in a log, an error message, a status answer or a test name.** A push server's host name is fine.
- **Only public Hermes surfaces.** Imports from Hermes are limited to what `hermes plugins validate` accepts (today: `hermes_constants`, `hermes_cli.config`, `hermes_cli.config_effective`). No reading of another plugin's files.
- **No declared Python dependencies.** `cryptography` comes with Hermes, which pins it exactly; a declared range that disagrees makes the plugin uninstallable.
- **No route parameter named `profile`**, in a path or a query. Hermes takes it as "route this to that profile's own plugins". The profile is `agent` here; a test checks it.
- **The message from the Hermes Mobile plugin is forwarded as it is.** Reading its `kind` is the limit.
- **`main` is what people install.** Hermes tracks the repository's HEAD. Everything goes through a pull request with the tests passing.
- **`dashboard/plugin_api.py` is imported by Hermes alone, by path.** `settings.py` and `store.py` take no relative imports for that reason; the rest is loaded through the package the routes file sets up.

## When the behaviour changes

Update `README.md`, `docs/protocol.md` and `CHANGELOG.md` in the same change. A change to a route or to what a device receives needs the Talaria apps to agree first: raise `PROTOCOL` only for a change an existing app cannot ignore.

## Checking a change

```sh
python -m pytest
hermes plugins validate .
```

Then in a throwaway Hermes container: install, register a device against a local push server, `hermes send -t push "test"`.
