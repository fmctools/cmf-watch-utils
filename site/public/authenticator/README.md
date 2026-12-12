# Authenticator

Browser imports and account management for the Authenticator Watch Pro 2 app.

Install the app from FMC, open it on the watch, and visit
https://cmf.arnv.dev/authenticator/ in Chrome or Edge. Select the watch in the
Bluetooth chooser and approve the matching code on the watch. Unlock the vault
with its four-digit PIN to manage accounts. Browser keys are generated during trusted
initial setup and saved inside the PIN-encrypted vault. Reopening the watch app
requires its PIN. Initial setup relies on the existing Bluetooth connection.

Imports are processed in the browser. The app generates TOTP codes offline.
The Security dialog explains the browser connection and vault limitations.

## Build

Run `npm ci` and `npm run build` in this directory after changing the worker,
transport or icon sources. Commit the generated bundles with their sources.
The Astro site copies these static files to `/authenticator/`.

The website uses Simple Icons, jsQR, Noble Ciphers and libsodium wrappers.
Dependency versions are recorded in `package-lock.json`. The local Geist font
is distributed under the SIL Open Font License.

## Service icons

The website uses a bundled Simple Icons catalogue. Common icons load immediately;
other icon paths load from this site as needed. Service names are matched against
known aliases, exact brand names and domains. Unknown services use initials.
No account labels are sent to an external icon service.

Website icons are selected automatically and do not change watch icons or TOTP
data. Brand marks remain subject to their owners’ trademark policies; the Simple
Icons dataset is CC0.
