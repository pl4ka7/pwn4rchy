#!/usr/bin/env bash
# Foreground Ncat listener, adapted from Oniomarchy's revshell.sh.
set -euo pipefail

port="${1:?usage: pwn4rchy-listener <port> <bind>}"
bind="${2:?usage: pwn4rchy-listener <port> <bind>}"

if [[ ! $port =~ ^[0-9]+$ ]]; then
  echo "pwn4rchy-listener: not a port number: $port" >&2
  exit 1
fi

if [[ $bind == *:* ]]; then
  exec ncat -l -n -v -6 "$bind" "$port"
fi
exec ncat -l -n -v "$bind" "$port"
