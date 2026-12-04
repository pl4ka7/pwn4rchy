#!/usr/bin/env bash
# Adapted from Oniomarchy install/security/tool-help.sh, commit
# 2cb7d76e622de387cb622b6be9294caa940dd3ae (see licenses/THIRD-PARTY.md).
# Explicitly requested probe only: never invoke sudo or start a tool bare.
# --help/-h are still passed to the tool and may have side effects.

set -uo pipefail

# Strip mise's shim/install dirs from PATH before probing or running
# anything, same filter install/apps/lib/clean-build-path.sh uses for
# AUR builds. Without this, a tool that execs a bare `python`/`pip` at
# runtime (not via its own shebang) resolves to mise's Python instead of
# the system one its package was actually built against — responder
# fails this way: its wrapper does `exec python Responder.py`, and
# mise's Python has no netifaces even though python-netifaces is
# installed system-wide. This only helps runtime PATH lookups, not a
# tool whose shebang already hardcodes a mise interpreter path (wfuzz,
# built before this fix existed — see notes/install-issues.md).
_oniomarchy_clean_path=""
IFS=':' read -ra _oniomarchy_path_parts <<< "$PATH"
for _oniomarchy_path_part in "${_oniomarchy_path_parts[@]}"; do
  case "$_oniomarchy_path_part" in
    */mise/*) continue ;;
  esac
  _oniomarchy_clean_path="${_oniomarchy_clean_path:+$_oniomarchy_clean_path:}$_oniomarchy_path_part"
done
export PATH="$_oniomarchy_clean_path"
unset _oniomarchy_clean_path _oniomarchy_path_parts _oniomarchy_path_part

tool="${1:?usage: pwn-tool-help <binary> [fixed-arguments...]}"
shift
prefix=("$@")

if ! command -v "$tool" >/dev/null 2>&1; then
  echo "pwn-tool-help: '$tool' is not on PATH — is its package still installed?" >&2
  exit 127
fi

probe_tmp=$(mktemp)
trap 'rm -f "$probe_tmp"' EXIT

# Does this output look like real usage text, rather than an error?
looks_like_help() {
  local out="$1"
  grep -qiE '(^|[^[:alnum:]])usage[:[:space:]]|^[[:space:]]*(options|commands|synopsis|usage)\b' <<<"$out" && return 0
  (( $(grep -cE '^[[:space:]]*-{1,2}[A-Za-z0-9]' <<<"$out") >= 3 ))
}

# Did the tool refuse for lack of privileges? Only meaningful when the
# output ISN'T already help — several tools' genuine help text mentions
# needing root (impacket's smbserver.py explains you must be root to bind
# port 445), and that must not trigger a spurious sudo prompt.
needs_root() {
  grep -qiE 'run (it )?as root|must be (run as )?root|requires? root|root privile|permission denied|operation not permitted|you (need|have) to be root' <<<"$1"
}

# Did the tool explicitly reject the flag we just passed? Several tools
# (airserv-ng, canlogserver) answer an unknown flag by printing the
# rejection AND then dumping their usage, which is still readable but
# leads with a spurious error — so a rejected flag is only used as a last
# resort, after the flags the tool actually accepts have been tried.
rejected_flag() {
  grep -qiE 'unrecognized option|invalid option|unknown option|illegal option|unknown flag|bad option|unknown shorthand' <<<"$1"
}

# Probe with stdin closed, so a tool that ignores the flag and goes
# straight to an interactive prompt (seproxy, sniff.py) hits EOF and
# exits instead of hanging this terminal before the user gets a shell.
#
# Output goes to a temp file rather than through a pipe on purpose: a
# tool that forks and keeps stdout open (canlogserver) would hold a pipe
# open past its own timeout, wedging the command substitution
# indefinitely. A file has no such writer to wait on.
#
# 8s is deliberate headroom, not a guess: every tool in this menu that
# answers a help flag does so in a second or less, JVM- and Ruby-backed
# ones (msfconsole, ghidra-analyzeHeadless, jadx) included.
PROBE_TIMEOUT=8
probe() {
  local rc
  : > "$probe_tmp"
  timeout -s KILL "$PROBE_TIMEOUT" "$@" </dev/null >"$probe_tmp" 2>&1
  rc=$?
  cat "$probe_tmp"
  return $rc
}

# This machine's own reachable addresses. Shown on every entry because a
# pentest menu is exactly where you keep needing your own IP — LHOST for
# a payload, the bind address of a listener, the URL to hand a target.
show_addresses() {
  local addrs
  addrs=$(ip -4 -o addr show scope global 2>/dev/null |
    awk '{split($4,a,"/"); printf "%s %s   ", $2, a[1]}' |
    sed 's/[[:space:]]*$//')
  [[ -n $addrs ]] && printf '\033[2mthis host: %s\033[0m\n' "$addrs"
  return 0
}

help_out=""
help_flag=""
root_flag=""
ignores_flags=0
# Usage text the tool printed only after complaining about the flag —
# kept as a fallback in case no flag is accepted cleanly.
fallback_out=""
fallback_flag=""

# Returns 0 once clean usage is in hand, 1 to keep looking.
try_flag() {
  local flag="$1" out rc
  out=$(probe "$tool" "${prefix[@]}" "$flag")
  rc=$?

  # Timed out: the tool ignored the argument and started doing its actual
  # job. Trying more would burn another timeout each and leave more
  # processes running.
  if (( rc == 124 || rc == 137 )); then
    ignores_flags=1
    return 1
  fi

  if looks_like_help "$out"; then
    if rejected_flag "$out"; then
      [[ -z $fallback_flag ]] && { fallback_out="$out"; fallback_flag="$flag"; }
    else
      help_out="$out"
      help_flag="$flag"
      return 0
    fi
  elif [[ -z $root_flag ]] && needs_root "$out"; then
    root_flag="$flag"
  fi
  return 1
}

# Explicit probes can still have side effects if a tool ignores these flags.
for flag in --help -h; do
  try_flag "$flag" && break
  (( ignores_flags )) && break
done

# A positional "help" can be interpreted as a real target; do not probe it.

if [[ -z $help_flag && -n $fallback_flag ]]; then
  help_out="$fallback_out"
  help_flag="$fallback_flag"
fi

# Every path prints the exact command it ran, in the same place and the
# same shape — including the man fallback, where what actually ran
# isn't just "<tool> <flag>". Prefixed with `$ ` so it reads as a command
# and can be copied straight back out.
show_cmd() {
  printf '\033[2m$ %s\033[0m\n' "$1"
}

printf '\n\033[1m%s\033[0m\n' "$tool"

# Nothing here is piped through a pager on purpose. `less` (even with -F)
# holds the terminal on any help longer than one screen, so you'd have to
# press q before reaching the shell this launcher exists to hand you.
# Printing straight out means the shell prompt follows immediately and
# the terminal's own scrollback keeps the long ones.
if [[ -n $help_flag ]]; then
  printf -v shown_command '%q ' "$tool" "${prefix[@]}" "$help_flag"
  show_cmd "${shown_command% }"
  echo
  printf '%s\n' "$help_out"

elif [[ -n $root_flag ]]; then
  printf 'The tool requested privileges for help. Run the desired command explicitly.\n'

elif (( ignores_flags == 0 && ${#prefix[@]} == 0 )) && man -w "$tool" >/dev/null 2>&1; then
  # No help flag, but a real man page exists (dirb, nikto, rtl_power and
  # friends only print usage when run bare, which would mean starting the
  # tool just to read its arguments).
  #
  # Piped through `col -bx` for two reasons at once: man sees a non-tty
  # and so skips its own pager (same no-pager rule as above), and col
  # strips the backspace-overstrike man uses for bold/underline, which
  # renders as "NNAAMMEE" without a pager to interpret it. Plain text,
  # no pager, every time. (col is util-linux — always present.)
  show_cmd "man $tool"
  echo
  man "$tool" 2>/dev/null | col -bx

else
  printf 'No help found; the tool was not started without arguments.\n'

fi

printf '\n\033[2m-- returning to prompt; enter arguments for %s --\033[0m\n' "$tool"
show_addresses
echo
