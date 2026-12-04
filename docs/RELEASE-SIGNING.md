# Firma dell'archivio di release

Un checksum dimostra integrità solo rispetto a un valore attendibile; non identifica chi ha pubblicato l'archivio. Il manutentore deve disporre di una chiave di firma dedicata, controllata personalmente, e pubblicarne il fingerprint tramite un canale indipendente. Non creare o pubblicare automaticamente chiavi o release.

Dopo il completamento delle verifiche di release e la generazione dell'archivio definitivo:

```sh
sha256sum pwn4rchy.tar.gz > pwn4rchy.tar.gz.sha256
gpg --local-user FINGERPRINT_DELLA_CHIAVE --armor --detach-sign pwn4rchy.tar.gz
gpg --verify pwn4rchy.tar.gz.asc pwn4rchy.tar.gz
sha256sum -c pwn4rchy.tar.gz.sha256
```

Chi riceve il pacchetto deve verificare che il fingerprint della chiave importata corrisponda a quello ottenuto da un canale attendibile separato, poi verificare firma e checksum. Una firma valida con una chiave non autenticata non dimostra l'identità del distributore. La candidata v1.0.0 è stata firmata con una chiave dedicata; l’identità della chiave deve essere autenticata tramite un canale indipendente.

`pwn upgrade --archive ARCHIVIO --signature FIRMA --keyring KEYRING --fingerprint FINGERPRINT_COMPLETO --dry-run` verifica una firma distaccata tramite `gpgv` e il fingerprint fornito prima di estrarre e avviare l'installer. Un keyring binario GnuPG esportato con `gpg --export` è sufficiente; la sua provenienza e il fingerprint vanno autenticati indipendentemente. La verifica è stata provata con una chiave effimera e con la chiave dedicata alla candidata v1.0.0. Non verifica online la freschezza e non isola l'installer firmato. Senza `--dry-run` applica le selezioni registrate; anche con `--dry-run` esegue il codice firmato.

Il controllo rifiuta anche gli stati di chiave revocata o scaduta e firma scaduta riportati da `gpgv`. Non scarica informazioni aggiornate: se il keyring fornito non contiene una revoca o non è aggiornato, non può conoscerla. Il manutentore deve distribuire e autenticare separatamente il keyring aggiornato.

Dopo la verifica, il comando mostra anche lo SHA-256 della copia privata dell'archivio effettivamente verificata ed estratta, utile per identificare la candidata nei resoconti. Il digest non aggiunge una garanzia di provenienza o freschezza oltre alla firma e al fingerprint verificati.

## Sequenza delle release firmate

Una futura release può includere nella radice dell'archivio un file `RELEASE.json`, firmato insieme al resto. Per esempio, una release ipotetica potrebbe contenere `{"format":1,"sequence":1,"version":"v1.0.0"}`. Le candidate di sviluppo e release usano sequenze distinte. Il manutentore deve scegliere una sequenza intera positiva, crescente e mai riutilizzata per archivi differenti; `version` è un'etichetta, non viene ordinata semanticamente. Il builder di sviluppo include `RELEASE.json` solo se presente e non lo genera automaticamente.

Per preparare una candidata non firmata con metadati validi già presenti, usare `python3 scripts/package.py --release --output PERCORSO_NUOVO.tar.gz`. Questa modalità richiede il percorso esplicito e rifiuta di sovrascrivere sia l'archivio sia il relativo checksum. Se la scrittura del checksum fallisce, l'archivio può rimanere senza checksum: verificare e gestire manualmente i file prima di riprovare con un nuovo percorso. La modalità non assegna una versione, non firma e non pubblica.

Il builder valida i metadati quando presenti e controlla che gli input richiesti esistano prima di costruire; un errore durante la scrittura dell'archivio lascia intatto quello precedente. Archivio e checksum sono comunque due file distinti, non un'operazione atomica congiunta: dopo un'interruzione o un errore verificare sempre il checksum prima di usare o firmare l'archivio. Questi controlli non dimostrano che tutti i contenuti siano corretti o pronti per la distribuzione.

In `pwn upgrade --archive`, dopo verifica della firma, la sequenza più alta **tentata** e lo SHA-256 sono registrati in `~/.local/state/pwn4rchy/signed-release-state.json` prima di eseguire l'installer. Un aggiornamento fallito può quindi lasciare una sequenza registrata anche se non è stato completato: si può riprovare lo stesso archivio. Il dry-run controlla senza registrare. Una sequenza inferiore, la stessa sequenza con contenuto diverso o un archivio non versionato dopo una release versionata sono rifiutati; `--allow-downgrade` consente un recupero esplicito, senza abbassare il massimo registrato. Gli aggiornamenti firmati effettivi sono serializzati con un lock distinto da quello usato dall'installer.

Il controllo è locale e riguarda soltanto `pwn upgrade --archive`: non dimostra che la release sia la più recente, non protegge da eliminazione o modifica dello stato, da versioni precedenti del client o da `--source`, e non registra installazioni iniziali eseguite direttamente. Prima del primo aggiornamento versionato non c'è una sequenza precedente con cui confrontare. Non sostituisce la verifica indipendente della chiave, la firma della release o un backup prima di una migrazione.
