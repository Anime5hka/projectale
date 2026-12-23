#!/bin/sh
# The checks to run before a push. They test the last commit, not unsaved edits.
#   sh scripts/check.sh
# To run them on every push:
#   ln -s ../../scripts/check.sh .git/hooks/pre-push
# Needs ruff and claude; with Docker it also runs the tests on Python 3.10 and 3.13.
set -eu
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE  # git sets these for hooks
root=$(git rev-parse --show-toplevel)
PATH="$root/.venv/bin:$PATH"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git -C "$root" archive -o "$work/src.tar" HEAD
mkdir "$work/src" && tar -xf "$work/src.tar" -C "$work/src"
cd "$work/src"

echo "ruff"
ruff check .
echo "plugin tests"
claude plugin test . >"$work/plugin.log" 2>&1 || { cat "$work/plugin.log"; exit 1; }

if docker info >/dev/null 2>&1; then
    for version in 3.10 3.13; do
        echo "Python $version"
        docker run --rm -v "$work/src:/src:ro" "python:$version-slim" sh -c \
            'cp -r /src /app && cd /app && python -m unittest discover -s tests' \
            >"$work/py.log" 2>&1 || { cat "$work/py.log"; exit 1; }
    done
else
    echo "Python (no Docker, so only the installed version)"
    python3 -m unittest discover -s tests
fi
echo "All checks passed."
