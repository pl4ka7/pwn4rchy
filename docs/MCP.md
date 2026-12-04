# Server MCP locali

Pwn4rchy offre un registro facoltativo di comandi per server MCP su stdio. Non installa server, non configura automaticamente gli agenti e non avvia server in background. Scegliere software attendibile e verificare separatamente provenienza, versione, licenza, dipendenze e strumenti esposti prima di registrarlo.

## Registro e avvio

```sh
pwn mcp add esempio -- /percorso/assoluto/del/server --opzione valore
pwn mcp list
pwn mcp run esempio
pwn mcp remove esempio
```

Il server deve essere un file eseguibile locale e il suo percorso deve essere assoluto. Gli argomenti sono passati direttamente come lista, senza interpretazione da shell. La registrazione non avvia il server; `run` lo esegue in primo piano e gli collega stdin, stdout e stderr. L'output stdout deve rispettare il protocollo MCP dello specifico server. Per sostituire un nome già registrato occorre prima rimuoverlo. Rimuovere la voce non arresta processi già avviati e non annulla operazioni svolte dal server.

Il registro si trova in `${XDG_CONFIG_HOME:-$HOME/.config}/pwn4rchy/mcp-servers.json`; il file creato dal programma ha permessi `0600`. Se il registro esistente non appartiene all'utente corrente, è accessibile a gruppo o altri, è un collegamento simbolico o è malformato, Pwn4rchy lo rifiuta senza correggerlo o sovrascriverlo. Gli argomenti sono salvati in chiaro: non inserirvi password, token o altre credenziali.

## Collegamento a un client

Un client che supporti un server MCP stdio avviato tramite comando può essere configurato manualmente per eseguire il percorso assoluto di Pwn4rchy con gli argomenti `mcp`, `run` e il nome registrato. Ad esempio, il comando è `$HOME/.local/bin/pwn` e gli argomenti sono `mcp run esempio`; usare la sintassi effettivamente documentata dal client, senza inserire la stringa in una shell. Se si usa `XDG_CONFIG_HOME` personalizzato, il client deve avviare Pwn4rchy con lo stesso valore. La disponibilità di questo percorso non configura né dimostra automaticamente la compatibilità con un particolare agente.

Il server eredita ambiente, directory di lavoro e privilegi del processo che lo avvia. Pwn4rchy **non applica sandbox, isolamento di rete, filtri per singolo tool MCP o gestione dei permessi dell'agente**. Registrare un server equivale a fidarsi del suo codice al momento dell'esecuzione; un client può inoltre applicare proprie conferme o restrizioni. Non usare il registro come deposito di segreti e valutare esplicitamente le capacità del server e le impostazioni del client.

## Prova circoscritta

In una VM Omarchy 4.5.0-3 x86-64, un client e un server sintetico basati sul pacchetto Arch `python-mcp` 1.29.0-1 hanno eseguito inizializzazione, scoperta e chiamata a uno strumento echo tramite `pwn mcp run`; non è stata verificata l'integrazione con un agente reale. La prova include aggiunta, rifiuto del duplicato, elenco e rimozione in un registro temporaneo. Il server di fixture non apre porte né esegue operazioni su sistemi esterni. I dettagli, il warning osservato e i limiti sono nel diario di sviluppo; i test automatici inclusi coprono anche le autorizzazioni del registro e i dati malformati.
