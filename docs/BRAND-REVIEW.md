# Revisione dell'identità prima della distribuzione

Stato: **revisione aperta**, nessuna autorizzazione specifica acquisita e nessun messaggio inviato. L'installer è un progetto indipendente che richiede un'installazione Omarchy esistente; non deve suggerire approvazione o affiliazione non verificate.

## Elementi da verificare

- Il wordmark `wordmark.svg` usa tracciati del font comunitario Omarchy Font, con licenza MIT e attribuzione incluse in `licenses/OMARCHY-FONT-MIT.txt`. La licenza del font non chiarisce da sola tutte le questioni relative a marchi o identità visiva.
- La [pagina ufficiale Omarchy Brand](https://omarchy.org/brand/) indica il marchio Omarchy come in attesa di registrazione e riserva i diritti. In quella pagina non è stata trovata un'autorizzazione specifica al nome o al wordmark Pwn4rchy.
- Il software Omarchy e gli asset di terzi hanno licenze e attribuzioni distinte, inventariate in `ASSET-PROVENANCE.md` e `licenses/THIRD-PARTY.md`. Il loro uso va verificato in base ai file effettivamente distribuiti.
- Le due skill Trail of Bits distribuite includono ciascuna `assets/trail-of-bits-mark.svg`, richiamato come icona da `agents/openai.yaml`. La licenza CC BY-SA conservata con le skill non risolve da sola i diritti sul marchio o sull'uso del logo. Occorre verificarne l'uso nella distribuzione prevista; al momento i file rimangono presenti e non è stata richiesta alcuna autorizzazione.

Serve una valutazione adeguata del nome, del wordmark, delle descrizioni e del rischio di confusione nel contesto della distribuzione prevista. La pagina sul marchio non stabilisce automaticamente che ogni riferimento descrittivo a Omarchy o ogni font derivato richieda una particolare autorizzazione: non è stata tratta una conclusione legale. Questa nota non è un parere legale.

## Bozza facoltativa per chiarimenti

Da revisionare e inviare solo su istruzione esplicita dell'utente; nessuna comunicazione è stata inviata.

> Subject: Question about an independent Omarchy customization project
>
> Hello Omarchy team, I am developing Pwn4rchy, an independent installer that customizes an existing Omarchy installation. It is not affiliated with or endorsed by Omarchy. The project uses Omarchy-compatible components and a Pwn4rchy wordmark built from the community Omarchy Font. Before public distribution, I would like to clarify whether you have guidelines or concerns about the project name, visual identity, and descriptive references to Omarchy. I can provide the current artwork and proposed attribution. Thank you.

La revisione e le eventuali condizioni per distribuire pubblicamente rimangono aperte. Il lavoro tecnico e i test in VM già documentati non costituiscono un'autorizzazione alla pubblicazione.
