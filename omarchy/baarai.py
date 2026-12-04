"""Prepare the pinned BaaRai Compose deployment without starting services.

The upstream file is adapted only when its complete content matches the
reviewed reference. Preparation does not fetch code or invoke Docker.
Reference: BaaRai/ARTEX v0.7.1, commit 6479ed70f339057118e32b93df238850eed658b7;
its AGPL-3.0 license is retained in licenses/AGPL-3.0.txt.
"""
import hashlib

from common import PwnError

REPOSITORY = 'https://github.com/BaaRai/ARTEX.git'
VERSION = 'v0.7.1'
V071_REVISION = '6479ed70f339057118e32b93df238850eed658b7'
REVISION = V071_REVISION
COMPOSE_SHA256 = '5a83992f256f005d33f564f4b854ab9000fc0cad465280038c44d5d65339661b'


def _compose_v071(content):
    if hashlib.sha256(content).hexdigest() != COMPOSE_SHA256:
        raise PwnError('BaaRai Compose reference differs from the reviewed revision.')
    try:
        text = content.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise PwnError('BaaRai Compose reference is not UTF-8.') from exc
    replacements = (
        ('context: .\n', 'context: ./source\n', 4),
        ('image: artex:local\n', 'image: pwn4rchy-baarai:0.7.1\n', 1),
        ('image: artex-runner:local\n', 'image: pwn4rchy-baarai-runner:0.7.1\n', 1),
        ('image: artex-worker:local\n', 'image: pwn4rchy-baarai-worker:0.7.1\n', 1),
        ('image: artex-egress-proxy:local\n', 'image: pwn4rchy-baarai-egress:0.7.1\n', 1),
        ('${ARTEX_WORKER_IMAGE:-artex-worker:local}', 'pwn4rchy-baarai-worker:0.7.1', 1),
        ('${ARTEX_EGRESS_PROXY_IMAGE:-artex-egress-proxy:local}', 'pwn4rchy-baarai-egress:0.7.1', 1),
        ('${ARTEX_TASK_NET_PREFIX:-artex-task-}', 'pwn4rchy-baarai-task-', 1),
        ('${ARTEX_EGRESS_NET:-egress-net}', 'pwn4rchy-baarai-egress', 2),
        ('${ARTEX_SANDBOX:-required}', 'required', 1),
        ('${ARTEX_RUNNER_URL:-http://artex-runner:8789}', 'http://artex-runner:8789', 1),
        ('ARTEX_UPDATE_CHECK: ${ARTEX_UPDATE_CHECK:-}', 'ARTEX_UPDATE_CHECK: "0"', 1),
        ('      - "${ARTEX_BIND_ADDR:-127.0.0.1}:8787:8787"\n', '      - "127.0.0.1:18788:8787"\n', 1),
        ('      - "127.0.0.1:8788:8788"\n', '', 1),
        ('restart: unless-stopped', 'restart: "no"', 3),
    )
    for old, new, expected in replacements:
        if text.count(old) != expected:
            raise PwnError('BaaRai Compose reference does not match the expected layout.')
        text = text.replace(old, new)
    return text


# Each retained revision needs its own reviewed adapter. A future pin change
# must not silently validate an old deployment using the new Compose format.
COMPOSE_ADAPTERS = {V071_REVISION: _compose_v071}
KNOWN_REVISIONS = frozenset(COMPOSE_ADAPTERS)


def compose_from_upstream(content, *, revision=None):
    """Adapt the reviewed Compose for the specified installed revision."""
    selected = REVISION if revision is None else revision
    adapter = COMPOSE_ADAPTERS.get(selected)
    if adapter is None:
        raise PwnError('No reviewed Compose adapter for this BaaRai revision.')
    return adapter(content)
