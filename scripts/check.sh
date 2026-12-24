#!/usr/bin/env bash
# Runs every check side by side and shows the output of those that failed.
cd "$(dirname "$0")/.." || exit 1
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
declare -A jobs

check() {
    local name=$1 folder=$2
    shift 2
    (cd "$folder" && "$@") >"$logs/$name" 2>&1 &
    jobs[$name]=$!
}

schema_is_current() {
    cp src/api/schema.ts "$logs/schema.ts"
    npm run --silent schema && git diff --no-index --exit-code "$logs/schema.ts" src/api/schema.ts
}

check pytest backend uv run pytest -n 4
check docker-tests backend uv run pytest -p no:cacheprovider --rootdir .. ../docker/tests
check ruff backend uv run ruff check . ../scripts ../docker/tests
check format backend uv run ruff format --check . ../scripts ../docker/tests
check mypy backend uv run mypy src tests
check skills . python3 scripts/check_skills.py
check lint frontend npm run lint
check types frontend npm run types
check page-tests frontend npm test
check schema frontend schema_is_current

failed=0
for name in "${!jobs[@]}"; do
    if wait "${jobs[$name]}"; then
        echo "ok      $name"
    else
        failed=1
        echo "FAILED  $name"
        cat "$logs/$name"
    fi
done
exit "$failed"
