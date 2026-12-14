#!/usr/bin/env bash
# v6 Section 6 transfer: send.sh FILE USER@HOST REMOTE_INBOX
# - never sends while this machine is measuring (local INBOX/MEASURING); waits while the destination is measuring (5 min)
# - rsync to X.part (bwlimit 40000), remote sha256 == local, then mv + X.sha256 + X.READY (READY always last)
# - network failure: retries after 1, 2, 4, 8, 8, ... min; after 1 h of failures exit 44 (P4)
set -u
F="$1"; T="$2"; I="$3"; X=$(basename "$F")
LOCAL_INBOX=/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/inbox
SSH="ssh -o BatchMode=yes -o ConnectTimeout=20"
L=$(sha256sum "$F" | cut -d' ' -f1); fail_since=""; wait=1
while :; do
  while [ -e "$LOCAL_INBOX/MEASURING" ]; do echo "$(date -u +%FT%TZ) local MEASURING, waiting 5 min"; sleep 300; done
  if $SSH "$T" "mkdir -p '$I'"; then
    if $SSH "$T" "test -e '$I/MEASURING'"; then echo "$(date -u +%FT%TZ) destination MEASURING, waiting 5 min"; sleep 300; continue; fi
    if rsync -a --partial --bwlimit=40000 -e "$SSH" "$F" "$T:$I/$X.part"; then
      R=$($SSH "$T" "sha256sum '$I/$X.part'" | cut -d' ' -f1)
      if [ "$R" = "$L" ]; then
        $SSH "$T" "mv '$I/$X.part' '$I/$X' && echo '$L  $X' > '$I/$X.sha256' && touch '$I/$X.READY'" && { echo "SENT $X $L -> $T:$I"; exit 0; }
      else echo "sha mismatch local=$L remote=$R; retrying"; fi
    fi
  fi
  now=$(date +%s); [ -z "$fail_since" ] && fail_since=$now
  if [ $((now - fail_since)) -ge 3600 ]; then echo "P4: 1 h of failures sending $X to $T"; exit 44; fi
  echo "$(date -u +%FT%TZ) failure; retry in $wait min"; sleep $((wait * 60)); [ $wait -lt 8 ] && wait=$((wait * 2))
done
