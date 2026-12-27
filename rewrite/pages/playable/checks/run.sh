#!/usr/bin/env bash
# Checks this page in a real browser, ten checks at a time: ./run.sh
# Needs Node, playwright-core (the repository's own `npm install` brings it) and Playwright's headless Chromium.
# Prints one line per check, and what failed. Pictures go to out/, which git ignores.
cd "$(dirname "$0")" && mkdir -p out || exit 1
port=8800
while read -r check; do port=$((port + 1)); printf 'PORT=%s %s\0' "$port" "$check"; done <<'LIST' | xargs -0 -P 10 -I{} bash -c '
  said=$(env {} 2>&1); bad=$(grep -vE "^ok |^no page errors" <<<"$said" | grep -E "FAIL|TEST|ERROR|Error")
  if [ -z "$bad" ] && grep -q "^no page errors" <<<"$said"; then echo "ok    $(grep -c "^ok " <<<"$said") passed   {}"
  else echo "FAIL  {}"; echo "${bad:-$said}"; exit 1; fi'
PART=V node skt.js
PART=H node skt.js
PART=N node skt.js
PART=M node skt.js
PART=C node skt.js
PART=W node skt.js
PART=R L=reef node wt.js
PART=I L=reef node wt.js
PART=N L=reef node wt.js
L=reef node last.js
PART=A node test.js
PART=B TUNES=checkout,calls node test.js
PART=B TUNES=parcels,market node test.js
PART=M node layt.js
PART=F node layt.js
PART=V node trk.js
PART=N node trk.js
PART=W node trk.js
PART=S SND=arcade node trk.js
PART=S SND=beat node trk.js
node phone.js
node new.js
node tour.js
node guard.js
node tags.js 1440
node tags.js 1920
node nar.js 390
node nar.js 720
node nar.js 1920
LIST
