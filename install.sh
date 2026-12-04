#!/bin/bash
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "$0")" && pwd -P)
exec python3 -B "$project_dir/omarchy/install.py" "$@"
