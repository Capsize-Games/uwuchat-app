# UwUChat desktop companion

The optional desktop companion uses a native QtWidgets shell for sign-in,
character selection, settings, and message entry. Its packaged conversation
renderer reuses UwUChat's Markdown component for lists, tables, code, and
KaTeX math. The renderer runs without network access; account and chat requests
stay in the native client. The companion opens the account's server-backed
history and does not create a second chatbot or local chat history.

Install the client and its sibling API package from the repository root:

```sh
python -m pip install ./packages/uwuchat-api-client \
  ./projects/uwuchat/desktop_companion
uwuchat-companion
```

With no address named, the companion uses the UwUChat app on this
computer at `http://127.0.0.1:8188`. If that app has saved a different
port number in its `node.json` file, the companion uses that number
instead. If UwUChat is not open yet, the companion says "UwUChat is
not open yet". While it waits, it keeps checking the saved port
number, so it still finds UwUChat when that app had to use another
port. When it can find the UwUChat Local Node app — named
by `UWUCHAT_NODE`, sitting next to the companion, or on the system
search path — it shows an **Open UwUChat** button that opens that app
and waits for it. Otherwise it asks you to open UwUChat Local Node,
which is in the same folder where you got this app, and carries on
by itself once UwUChat is open.

Pass `--origin` to select a different UwUChat instance. HTTP is
accepted only for loopback addresses. When the origin is local Vite
on port 5173, API traffic defaults to port 8080. Use `--api-origin`
for another trusted API origin. Remote instances must use HTTPS.
Sign in with the same email or username and password used by the
UwUChat client. The Capsize sign-in button opens the configured
issuer in the system browser and returns to the native app at its
loopback callback. Pass `--oidc-issuer` when the issuer differs from
the API origin.

The window includes character selection, existing conversation history, chat,
Capsize account linking, social connection settings, and recovery-key controls.
Capsize chat sign-in remains locked until the UwUChat password unlocks the
existing encrypted history. Social access is requested for each read or write
action; provider credentials are submitted only when adding a connection.
The ghost image appears in the app header and sign-in view. **Keep on top**
requests an always-on-top window from the desktop
window manager. If a system tray is available, closing the window collapses it
to the draggable ghost; Escape does the same. Select the tray icon or ghost to
show the window. The tray menu can also quit the app. Wayland compositors may
limit always-on-top behavior.

Run `uwuchat-companion --background` to start with the ghost
launcher shown. `--toggle` shows or collapses a running instance, and `--quit`
exits it. Repeated launches contact the running process through an owner-only
local socket. The companion holds no UwUChat server or model code. It
never opens them itself; **Open UwUChat** only opens the separate
UwUChat Local Node app, and closing the companion does not close that
app.

The UwUChat token pair and authorized Capsize token sessions are stored in
`AIRUNNER_BASE_PATH/uwuchat-companion/uwuchat-token` with owner-only file and
`capsize-session.json` respectively, with owner-only file and directory
permissions on POSIX systems. Theme and last-character preferences are stored
as non-secret settings. If `AIRUNNER_BASE_PATH` is unset, the
established AIRunner data directory `~/.local/share/airunner` is used. The
companion does not persist chat transcripts or recovery keys locally. Recovery
keys are shown once in memory; copy and save one in a password manager before
continuing. Closing the recovery dialog clears its secret fields.

This package is MIT-licensed under the repository license. Qt for Python and
the packaged transcript dependencies are separate runtime components; see
`THIRD_PARTY_NOTICES.md` and `TRANSCRIPT_THIRD_PARTY_NOTICES.txt` for licensing
information.

## Headless checks

Build and run the widget and lifecycle checks from the repository root:

```sh
docker build -f projects/uwuchat/desktop_companion/Dockerfile.test \
  -t uwuchat-companion-test .
docker run --rm uwuchat-companion-test
```

Build the packaged transcript from the repository's installed client
dependencies before building the wheel:

```sh
sh projects/uwuchat/desktop_companion/build_transcript.sh
```
