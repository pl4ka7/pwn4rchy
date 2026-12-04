_pwn_completion() {
  local current previous command words
  current=$2
  previous=$3
  command=$1
  if (( COMP_CWORD == 1 )); then
    words='tools binaries menu-sync skills profiles selections upgrade install update doctor launch launch-extra ai mcp artex sample lab file-server listener proxy-ca honeypot remote services system-service theme boot login rollback'
  else
    case "${COMP_WORDS[1]}" in
      tools) words='--catalog --json' ;;
      binaries) if (( COMP_CWORD == 2 )); then words=$("$command" completion-ids); else words='--json'; fi ;;
      menu-sync) words='--dry-run' ;;
      skills) words='--json' ;;
      profiles) words='--json' ;;
      selections) words='--json' ;;
      upgrade) if [[ $previous == --source ]]; then compopt -o dirnames; return; elif [[ $previous == --archive || $previous == --signature || $previous == --keyring ]]; then compopt -o default; return; else words='--source --archive --signature --keyring --fingerprint --dry-run'; fi ;;
      install) words="$("$command" completion-ids) --dry-run" ;;
      launch)
        if (( COMP_CWORD == 2 )); then
          words=$("$command" tools --json | jq -r '.[] | select(.status == "ready") | .id')
        else
          compopt -o default
          return
        fi ;;
      launch-extra) if (( COMP_CWORD == 2 )); then words='nmap aircrack radare2 sleuthkit binwalk volatility masscan sqlmap nikto metasploit impacket hydra kismet foremost gobuster ghidra wireshark'; else compopt -o default; return; fi ;;
      update) words='--apply' ;;
      ai) if [[ $previous == ai ]]; then words='status install cuda start stop logs list pull run models-dir'; elif [[ $previous == models-dir ]]; then compopt -o dirnames; return; fi ;;
      mcp) [[ $previous == mcp ]] && words='list add remove run' ;;
      artex) if [[ $previous == artex ]]; then words='install status start stop logs open backup'
             elif [[ $previous == backup ]]; then compopt -o default; return; fi ;;
      sample) if [[ $previous == sample ]]; then words='inspect demo'; else compopt -o default; return; fi ;;
      lab) [[ $previous == lab ]] && words='status start stop open logs serve' ;;
      file-server) if [[ $current == -* ]]; then words='--bind --port'; else compopt -o dirnames; return; fi ;;
      listener) words='--bind' ;;
      proxy-ca) compopt -o default; return ;;
      honeypot) [[ $previous == honeypot ]] && words='init config check start stop status logs' ;;
      remote) [[ $previous == remote ]] && words='status install start stop' ;;
      services)
        if [[ $previous == services ]]; then words='status start stop'; else words='lab ollama honeypot desktop'; fi ;;
      system-service) if [[ $previous == system-service ]]; then words='status start stop restart'; else words='ssh postgresql apache nginx'; fi ;;
      theme)
        if [[ $previous == theme ]]; then words='current list set'
        elif [[ $previous == set ]]; then words="$(omarchy theme list)"; fi ;;
      boot)
        if [[ $previous == boot ]]; then words='check apply rollback'
        elif [[ $previous == apply ]]; then words='--confirm'; fi ;;
      login) [[ $previous == login ]] && words='check apply rollback' ;;
    esac
  fi
  mapfile -t COMPREPLY < <(compgen -W "$words" -- "$current")
}
complete -F _pwn_completion pwn
