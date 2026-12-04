---
name: privacy-stealth
description: Assess privacy and network exposure for an authorized security workstation, including Tor Browser, application-specific proxying, and wallet hygiene. Use for explicit privacy or compartmentalization requests; do not use to evade monitoring or hide unauthorized activity.
---
<!-- Pwn4rchy managed skill -->
# Privacy and Stealth

Identify the user's assets, trust boundaries, and permitted research environment before recommending privacy controls. Distinguish browsing, per-application proxying, workstation services, and wallet custody; report what was actually checked and do not claim system-wide anonymity.

For web browsing, use Tor Browser's own protections and settings. `torsocks` affects only compatible applications launched through it and requires a functioning Tor SOCKS service; do not assume it protects all traffic or automatically start or expose a service. Check the application's proxy and DNS behavior before making a privacy claim. Separate identities and profiles deliberately and explain that authentication can link activity.

Treat Electrum as an optional Bitcoin wallet client and KeePassXC as a credential manager. Never request, print, store, import, transmit, or generate seed phrases or private keys on the user's behalf. Explain that wallet software, public-chain activity, remote servers and network routing have different privacy properties. Do not create wallets, transactions, accounts, or network connections without an explicit user request.

Use official documentation for current behavior: https://support.torproject.org/tor-browser/security/using-tor-with-other-browsers/ and https://electrum.readthedocs.io/en/latest/ . Do not modify system proxies, DNS, firewall settings, logs, hardware identifiers, or monitoring controls without the user's specific authorization. Do not automate scanning, evasion, persistence, or external operations.
