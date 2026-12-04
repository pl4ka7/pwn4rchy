#!/usr/bin/env bash
# Foreground HTTP file server, adapted from Oniomarchy's http-server.sh.
set -euo pipefail

dir="${1:?usage: pwn4rchy-file-server <dir> <port> <bind>}"
port="${2:?usage: pwn4rchy-file-server <dir> <port> <bind>}"
bind="${3:?usage: pwn4rchy-file-server <dir> <port> <bind>}"

if [[ ! -d $dir ]]; then
  echo "pwn4rchy-file-server: no such directory: $dir" >&2
  exit 1
fi
if [[ ! $port =~ ^[0-9]+$ ]]; then
  echo "pwn4rchy-file-server: not a port number: $port" >&2
  exit 1
fi

cd -- "$dir"
exec /usr/bin/python3 -m http.server --bind "$bind" "$port"
