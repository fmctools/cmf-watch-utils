# Authenticator

Browser imports and account management for the Authenticator Watch Pro 2 app.

Install the app from FMC, open it on the watch, and visit
https://cmf.arnv.dev/authenticator/ in Chrome or Edge. Select the watch in the
Bluetooth chooser and approve the matching code on the watch. Unlock the vault
with its four-digit PIN to manage accounts.

Imports are processed in the browser. The app generates TOTP codes offline.
The Security dialog explains the browser connection and vault limitations.

## Build

Run `npm ci` and `npm run build` in this directory after changing the worker,
transport or icon sources. Commit the generated bundles with their sources.
The Astro site copies these static files to `/authenticator/`.

The website uses Simple Icons, jsQR, Noble Ciphers and libsodium wrappers.
Dependency versions are recorded in `package-lock.json`. The local Geist font
is distributed under the SIL Open Font License.
