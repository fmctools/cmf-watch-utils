---
title: Authenticator
description: Offline verification codes and browser account management for Watch Pro 2.
---

[Open Authenticator](https://cmf.arnv.dev/authenticator/)

Authenticator generates time-based verification codes on Watch Pro 2. Accounts can be
added and edited on the watch, or imported through the website from Ente Auth backups,
Google Authenticator QR codes and setup links.

Install the app from the [FMC app catalogue](https://fmc.tools/apps), open it on the watch,
and set a four-digit PIN. On the website, select **Connect watch**, choose the watch in
the browser's Bluetooth chooser and approve the matching code on the watch. Chrome or
Edge with Web Bluetooth is required for the browser connection.

A loader with the memory service supports up to 20 accounts. Older loaders support six.
Codes are generated offline. Keep the watch's time accurate and retain a backup in the
original authenticator.

The website processes imports in the browser. Its **Security** dialog describes the
connection and storage protections. The four-digit PIN has a small search space, so a
copy of the encrypted vault can be attacked offline.

The browser link is saved inside the watch’s encrypted vault. After reopening the app,
enter its PIN to reconnect from the same browser. Clearing browser data requires
approving a new link; accounts already on the watch remain there. Resetting
Authenticator deletes its accounts, PIN and browser link.

During initial linking, the browser sends its new link key over the existing
Bluetooth connection. This step relies on a trusted setup environment. Later
account transfers use AES-SIV. The app rejects repeated request counters while
it is running; counters are not retained across app restarts. This is not a
hardware-backed security boundary. Website service icons are selected locally
and do not change the watch’s account monograms.
