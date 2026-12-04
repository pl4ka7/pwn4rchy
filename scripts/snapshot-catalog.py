#!/usr/bin/env python3
"""Capture catalog metadata from the configured local pacman sync databases."""
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
catalog = json.loads((ROOT / 'omarchy/catalog.json').read_text())
tools = catalog['tools']
packages = sorted({package for item in tools.values() for package in [item['package'], *item.get('requires_packages', [])]}
                  | {'extra/git', 'extra/docker-compose', 'extra/docker-buildx'})
result = subprocess.run(['pacman', '-Si', '--', *packages], capture_output=True, text=True,
                        env={**os.environ, 'LC_ALL': 'C'}, check=False)
if result.returncode:
    raise SystemExit('pacman metadata lookup failed; no snapshot written:\n' + result.stderr)

metadata = {}
for block in result.stdout.strip().split('\n\n'):
    fields = {}
    key = None
    for line in block.splitlines():
        match = re.match(r'^([^:]+?)\s*:\s*(.*)$', line)
        if match and not line.startswith(' '):
            key, value = match.groups()
            fields[key.strip()] = value.strip()
        elif key and line.startswith(' '):
            fields[key] += ' ' + line.strip()
    if 'Repository' in fields and 'Name' in fields:
        metadata[fields['Repository'] + '/' + fields['Name']] = fields
missing = set(packages) - set(metadata)
if missing:
    raise SystemExit('Metadata missing; no snapshot written: ' + ', '.join(sorted(missing)))

def cell(value):
    return str(value).replace('|', '\\|').replace('\n', ' ')

stamp = datetime.now().astimezone().isoformat(timespec='seconds')
rows = [
    '# Inventario del catalogo — database pacman locale', '',
    f'Rilevato il {stamp} con `pacman -Si` sui database sincronizzati presenti, senza aggiornare il sistema.',
    f'{len(tools)} voci, {len(packages)} pacchetti distinti: {dict(Counter(p.split("/")[0] for p in packages))}.',
    'La presenza nel database non prova installazione, esecuzione, aggiornamento riuscito, sicurezza o supporto hardware. '
    'I dati possono essere obsoleti e vanno verificati prima di ogni release. '
    'Le prove effettive sono nel diario `DEVELOPMENT-STEPS.md` della copia di sviluppo, non incluso in questo archivio.', '',
    'Le voci esterne indicano il pacchetto di supporto Arch, non il pacchetto upstream: '
    '`vibe` usa uv e una wheel Mistral, `strix` usa pipx e una wheel Strix; '
    'ARTEX è opzionale e usa una build BaaRai fissata: l\'inventario include anche git, docker-compose '
    'e docker-buildx, richiesti separatamente dal relativo installer, con limiti documentati.', '',
    '## Voci', '', '| ID | Categoria | Funzione | Pacchetto di supporto | Comando | Stato di selezione |',
    '|---|---|---|---|---|---|',
]
for key, item in tools.items():
    selection = 'esplicita' if item.get('manual') else 'standard'
    package_display = ', '.join([item['package'], *item.get('requires_packages', [])])
    rows.append('| ' + ' | '.join(map(cell, (key, item['category'], item['label'], package_display,
                                            item['command'], selection))) + ' |')
rows += ['', '## Metadati dei pacchetti Arch', '',
         'Le dipendenze sono quelle obbligatorie dirette dichiarate dal database; '
         'non rappresentano una verifica delle dipendenze transitive o dei componenti upstream esterni.', '',
         '| Pacchetto | Versione | Architettura | Licenze dichiarate | Dipendenze dirette | Upstream |',
         '|---|---|---|---|---|---|']
for package in packages:
    fields = metadata[package]
    repo, name = package.split('/')
    arch = fields['Architecture']
    arch_link = f'https://archlinux.org/packages/{repo}/{arch}/{name}/'
    upstream = fields.get('URL', 'None')
    values = (f'[{package}]({arch_link})', fields['Version'], arch, fields['Licenses'],
              fields['Depends On'], upstream)
    rows.append('| ' + ' | '.join(map(cell, values)) + ' |')
rows += ['', 'La licenza indicata è quella dichiarata dal pacchetto Arch, non una revisione legale '
         'della redistribuzione. Le versioni esterne, i rispettivi aggiornamenti e i launcher richiedono '
         'verifiche separate; una voce catalogata non è necessariamente installabile o testata.', '']
(ROOT / 'docs/CATALOG-SNAPSHOT.md').write_text('\n'.join(rows))
print(f'Wrote metadata for {len(tools)} entries and {len(packages)} packages.')
