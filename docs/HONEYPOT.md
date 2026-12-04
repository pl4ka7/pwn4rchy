# Configurable HTTP honeypot

Pwn4rchy provides a minimal, low-interaction HTTP honeypot. It sends a configurable static response and records structured request events in the user journal. It is not a full emulation of another service, an intrusion prevention system, or an isolation boundary. It does not inspect request bodies, record headers, store credentials, run received content, or initiate scans.

The installer creates `~/.config/pwn4rchy/honeypot.json` only if absent. It never replaces existing configuration. Defaults bind to `127.0.0.1:8787`, answer HTTP 404 with `Not found`, and do not record request paths. `pwn honeypot config` shows the configuration; edit the JSON in an editor and run `pwn honeypot check` before starting. `pwn honeypot init` recreates the default only if the file is missing.

- `bind_address`: numeric IPv4 address; default `127.0.0.1`.
- `port`: unprivileged port 1024–65535; default `8787`.
- `allow_non_loopback`: defaults to `false`; must be explicitly changed to `true` for a LAN or other non-loopback address. Ensure the chosen interface and any firewall rules match the intended environment.
- `status_code`: one of 200, 400, 401, 403, 404 or 500.
- `response_body`: UTF-8 text, at most 4096 bytes.
- `record_path`: defaults to `false`; if enabled, up to 256 path characters are logged, without the query string. Paths may contain sensitive information.

Use `pwn honeypot start`, `status`, `logs`, and `stop`, or the native menu under CTF, Labs & Diagnostics → HTTP honeypot. Logs contain time, source IP, HTTP method and response code. They go to `journalctl --user -u pwn4rchy-honeypot.service`; journal retention is managed by systemd. No log retention period is configured by Pwn4rchy. Request paths are omitted by default. Source IPs are personal data in some contexts: handle access and retention appropriately.

No service starts or is enabled at installation. Configuration changes take effect after stopping and restarting the service. Network-facing use is an explicit choice and should be limited to systems and networks the operator is authorized to monitor.
