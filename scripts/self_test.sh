#!/usr/bin/env bash
# Runs whole rehearsals on every broken fake project and on the correct one.
cd "$(dirname "$0")/../backend" || exit 1
exec uv run pytest -n 4 -m self_test "$@"
