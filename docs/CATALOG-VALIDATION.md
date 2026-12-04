# Stato delle prove delle voci del catalogo

Fotografia delle prove registrate fino al 2026-12-02, con aggiornamenti circoscritti del 2026-12-03. I log collegati sono nella copia di sviluppo e non sono inclusi nell’archivio; gli esiti sono riferiti alle VM e ai candidati identificati in `DEVELOPMENT-STEPS.md` e `SESSION-HANDOFF.md`. Una finestra iniziale, un aiuto o un esito zero non attestano sicurezza, installazione in altre configurazioni o funzionamento completo. Le voci non elencate nei log usati restano non verificate.

| ID | Categoria | Evidenza circoscritta | Log |
|---|---|---|---|
| dns | recon | Risposta DNS sintetica ottenuta su loopback; DNS pubblico non verificato | [dns-fixture-vm.log](test-results/step-03/dns-fixture-vm.log) |
| interfaces | network | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| sockets | network | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| wireshark | network | Finestra iniziale aperta dal menu; funzioni non tutte verificate | [catalog-gui-vm.log](test-results/step-03/catalog-gui-vm.log) |
| pcap | network | PCAP sintetico vuoto aperto dal menu; avviso D-Bus da valutare | [pcap-menu-vm.log](test-results/step-03/pcap-menu-vm.log) |
| tshark | network | Gerarchia UDP letta da PCAP sintetico; cattura live non verificata | [catalog-artifact-fixtures-vm.log](test-results/step-03/catalog-artifact-fixtures-vm.log) |
| tcpdump | network | Pacchetto UDP letto da PCAP sintetico; cattura live non verificata | [catalog-artifact-fixtures-vm.log](test-results/step-03/catalog-artifact-fixtures-vm.log) |
| bandit | web | Regola B101 rilevata su sorgente sintetico; uscita 1 attesa | [catalog-artifact-fixtures-vm.log](test-results/step-03/catalog-artifact-fixtures-vm.log) |
| headers | web | Controllo o fixture locale: uscita zero; vedi limiti nel diario | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| sarif | vulnerability | Due risultati sintetici; livello assente indicato come non specificato | [catalog-artifact-sarif-fixed-vm.log](test-results/step-03/catalog-artifact-sarif-fixed-vm.log) |
| lynis | vulnerability | Audit locale non privilegiato, uscita zero | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| checksec | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| elf | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| ghidra | reverse | Dialogo iniziale aperto, accordo non accettato | [catalog-gui-vm.log](test-results/step-03/catalog-gui-vm.log) |
| cutter | reverse | Finestra iniziale aperta dal menu; funzioni non tutte verificate | [catalog-gui-vm.log](test-results/step-03/catalog-gui-vm.log) |
| gdb | reverse | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| file | forensics | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| yara | forensics | Regola sintetica provata con match e assenza di match | [catalog-artifact-fixtures-vm.log](test-results/step-03/catalog-artifact-fixtures-vm.log) |
| binwalk | forensics | Controllo o fixture locale: uscita zero; vedi limiti nel diario | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| volatility | forensics | Errore su immagine sintetica vuota; causa e memoria reale non verificate | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| identity-local | identity | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| kerberos | identity | Nessuna cache credenziali nella VM; autenticazione non verificata | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| iw | wireless | Comando eseguito senza dispositivi elencati; hardware non verificato | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| wavemon | wireless | Errore visibile senza interfaccia; interazione con hardware non verificata | [wavemon-fixed-vm.log](test-results/step-03/wavemon-fixed-vm.log) |
| keepassxc | crypto | Finestra iniziale aperta dal menu; funzioni non tutte verificate | [catalog-gui-vm.log](test-results/step-03/catalog-gui-vm.log) |
| password-quality | crypto | Prompt nascosto e punteggio su passphrase sintetica | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| sha256 | crypto | Hash di fixture locale confrontato con SHA-256 atteso | [catalog-artifact-fixtures-vm.log](test-results/step-03/catalog-artifact-fixtures-vm.log) |
| trivy | cloud | Fixture locale con controlli incorporati; aggiornamento controlli non verificato | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| podman | cloud | Elenco immagini locali vuoto; nessun container avviato | [podman-fix-vm.log](test-results/step-03/podman-fix-vm.log) |
| kubectl | cloud | Controllo o fixture locale: uscita zero; vedi limiti nel diario | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| ollama | ai | Servizio reale avviato in VM con archivio vuoto; inferenza e GPU non verificate | [step-04-ollama-empty-vm.log](test-results/step-04-ollama-empty-vm.log) |
| ollama-cuda | ai | Non provato individualmente nei log riepilogati | — |
| mcp | ai | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| tor-browser | privacy | Downloader iniziale fermo allo 0%; browser non verificato | [catalog-extra-gui-vm.log](test-results/step-03/catalog-extra-gui-vm.log) |
| processes | training | btop aperto e chiuso dal menu nella VM | [monitor-launchers-vm.log](test-results/step-03/monitor-launchers-vm.log) |
| journal | training | Controllo o fixture locale: uscita zero; vedi limiti nel diario | [catalog-workflows-vm.log](test-results/step-03/catalog-workflows-vm.log) |
| gcc | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| clang | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| nasm | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| afl | fuzzing | Fixture locale con strumentazione NATIVE riuscita; compilazione predefinita fallita | [afl-native-fixture-vm.log](test-results/step-03/afl-native-fixture-vm.log) |
| radare2 | reverse | Metadati ELF letti in VM; analisi completa non verificata | [forensics-fixtures-vm.log](test-results/step-03/forensics-fixtures-vm.log) |
| zap | web | Dialogo iniziale aperto; nessuna scansione, tema chiaro proprio | [catalog-extra-gui-vm.log](test-results/step-03/catalog-extra-gui-vm.log) |
| nmap | network | Launcher interattivo: versioni senza/con sudo in VM; nessuna scansione | [terminal-nmap-vm.log](test-results/step-03/terminal-nmap-vm.log) |
| masscan | network | Versione 1.3.2 mostrata; uscita 1 anche per --version; nessuna scansione | [step-04-catalog-informational-vm.log](test-results/step-04-catalog-informational-vm.log) |
| sqlmap | web | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| nikto | web | Dipendenza aggiunta; versione mostrata, scansione non eseguita | [nikto-version-vm.log](test-results/step-03/nikto-version-vm.log) |
| metasploit | vulnerability | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| pwndbg | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| pwntools | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| ropgadget | exploit-development | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| impacket | identity | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| hashcat | crypto | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| john | crypto | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| hydra | crypto | Aiuto e sintassi mostrati con -h; uscita 255; nessuna connessione | [step-04-catalog-informational-vm.log](test-results/step-04-catalog-informational-vm.log) |
| aircrack | wireless | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| kismet | wireless | Versione 2025.09.0 mostrata; uscita 1 anche per --version; hardware non verificato | [step-04-catalog-informational-vm.log](test-results/step-04-catalog-informational-vm.log) |
| foremost | forensics | PNG sintetico recuperato esattamente da fixture locale; casi reali non verificati | [forensics-fixtures-vm.log](test-results/step-03/forensics-fixtures-vm.log) |
| gnupg | crypto | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| stealth-browser | stealth | Non provato individualmente nei log riepilogati | — |
| torsocks | stealth | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| electrum | stealth | Condizioni iniziali mostrate, non accettate; nessun portafoglio | [catalog-extra-gui-vm.log](test-results/step-03/catalog-extra-gui-vm.log) |
| libfuzzer | fuzzing | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| gobuster | web | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| rustscan | network | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| exiftool | forensics | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| sleuthkit | forensics | Partizione MBR sintetica letta in VM; immagini reali non verificate | [forensics-fixtures-vm.log](test-results/step-03/forensics-fixtures-vm.log) |
| scapy | network | Aiuto e console avviata/chiusa con input sintetico | [scapy-start-vm.log](test-results/step-03/scapy-start-vm.log) |
| strace | reverse | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| ltrace | reverse | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| hexyl | forensics | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| ghex | forensics | Finestra iniziale aperta; successiva chiusura del test interrotta | [catalog-gui-first-vm.log](test-results/step-03/catalog-gui-first-vm.log) |
| upx | reverse | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| wayvnc | training | Framebuffer RFB di un pixel e handshake attraverso tunnel SSH di prova sulla stessa VM; controllo desktop non verificato | [step-04-remote-ssh-tunnel-vm.log](test-results/step-04-remote-ssh-tunnel-vm.log) |
| tcpdump-live | network | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| tshark-live | network | Aiuto o fixture locale: uscita zero; funzione completa non verificata | [catalog-smoke-vm.log](test-results/step-03/catalog-smoke-vm.log) |
| openrgb | training | Non eseguito: vincolo utente sui LED | — |
| vibe | ai | Onboarding aperto; provider sintetico loopback riuscito; autenticazione Mistral non verificata | [vibe-loopback-retry.log](test-results/step-03/vibe-loopback-retry.log) |
| strix | ai | Opzionale; help/versione storici su host, workflow non verificato | — |
| artex | ai | BaaRai: installazione, avvio e health provati in VM; login, task AI e aggiornamento non verificati | [step-04-baarai-adapter-vm.log](test-results/step-04-baarai-adapter-vm.log) |

Gli strumenti opzionali e quelli che richiedono credenziali, rete o hardware non diventano approvati o supportati solo perché figurano nel catalogo. Le prove non sostituiscono la revisione delle licenze e delle dipendenze.
