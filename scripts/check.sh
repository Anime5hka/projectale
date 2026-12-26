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

# Each check runs in the background with its own log; a failed one leaves a .failed file.
start() {
    name=$1; shift
    { "$@" >"$work/$name.log" 2>&1 || touch "$work/$name.failed"; } &
    names="$names $name"
}
names=""
# "validate" passes with a type error, as a warning
types() {
    out=$(claude plugin validate . 2>&1) || { echo "$out"; return 1; }
    ! echo "$out" | grep "error TS"
}

in_docker() {
    docker run --rm -v "$work/src:/src:ro" "python:$1-slim" sh -c \
        'cp -r /src /app && cd /app && python -m unittest discover -s tests'
}

start ruff ruff check .
start plugin claude plugin test .
start types types
if docker info >/dev/null 2>&1; then
    start python-3.10 in_docker 3.10
    start python-3.13 in_docker 3.13
else
    echo "No Docker, so the tests run only on the installed Python."
    start python python3 -m unittest discover -s tests
fi
wait

failed=0
for name in $names; do
    if [ -e "$work/$name.failed" ]; then
        failed=1; echo "FAILED: $name"; cat "$work/$name.log"
    else
        echo "ok: $name"
    fi
done
exit $failed
