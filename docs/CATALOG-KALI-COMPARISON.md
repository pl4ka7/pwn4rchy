# Catalogo Pwn4rchy e riferimento funzionale Kali

Confronto del 2026-12-02 con i [metapacchetti Kali](https://www.kali.org/docs/general-use/metapackages/) e la [lista ufficiale dei tool Kali](https://www.kali.org/tools/). Le corrispondenze riguardano gli ambiti, non equivalenza dei contenuti o copertura completa. Pwn4rchy usa pacchetti Arch e non aggiunge repository o pacchetti Kali. Le versioni Arch osservate sono in `CATALOG-SNAPSHOT.md`; i singoli launcher richiedono prove separate.

| Ambito del menu Kali | Voci o categorie Pwn4rchy collegate | Differenze e lacune |
|---|---|---|
| Information gathering | Recon, Network: `dig`, Nmap, RustScan | Recon contiene solo un'azione DNS; OSINT, enumerazione DNS e raccolta dati estesa non sono coperte dal solo menu Recon. |
| Vulnerability | Vulnerability: Lynis, SARIF, Metasploit | SARIF riassume risultati esistenti; non è uno scanner. Non equivale al metapacchetto Kali. |
| Web e database | Web: ZAP, sqlmap, Nikto, Gobuster | sqlmap è uno strumento relativo ai database, ma manca una categoria database dedicata e non sono coperte tutte le funzioni Kali. |
| Passwords | Crypto: Hashcat, John, Hydra, pwscore | Strumenti diversi e privilegi/requisiti hardware vanno verificati individualmente. |
| Wireless | Wireless: iw, wavemon, aircrack-ng, Kismet | Nessuna copertura dichiarata per Bluetooth, RFID, SDR o hardware radio specifico; la disponibilità dei dispositivi non è presunta. |
| Reverse engineering e fuzzing | Reverse, Exploit Development, Fuzzing: Ghidra, GDB, radare2, AFL++, clang | Categorie sovrapposte solo in parte; il funzionamento dei launcher e le dipendenze devono essere provati. |
| Exploitation e post-exploitation | Vulnerability, Identity: Metasploit e Impacket | Copertura molto parziale; nessun processo automatico di attacco. |
| Sniffing e spoofing | Network: Wireshark, tshark, tcpdump, Scapy | Copertura soprattutto acquisizione e analisi; privilegi, interfacce e hardware non sono garantiti. |
| Forensics | Forensics: YARA, binwalk, Volatility, Sleuth Kit, Foremost | Copertura parziale; un'immagine di memoria reale non è stata verificata. |
| Social engineering | Nessuna categoria equivalente | Lacuna esplicita, senza introdurre strumenti non valutati. |
| Reporting | Sintesi SARIF | Non è presente una suite di reporting equivalente. |

Cloud, AI/MCP, Privacy, Stealth e Labs sono organizzazioni aggiuntive Pwn4rchy, non metapacchetti equivalenti di Kali. Le voci OpenRGB esistenti non vengono eseguite nelle prove: nessun LED va modificato. ARTEX rimane non approvato. Le selezioni standard per categoria e le componenti opzionali del catalogo sono meccanismi Pwn4rchy, non cloni dei profili Kali; il profilo completo è stato installato soltanto nel perimetro VM già documentato.
