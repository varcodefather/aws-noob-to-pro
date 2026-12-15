#!/usr/bin/env bash
set -eu
export GIT_AUTHOR_NAME=Demo GIT_AUTHOR_EMAIL=demo@example.org GIT_COMMITTER_NAME=Demo GIT_COMMITTER_EMAIL=demo@example.org
mkdir invoices
cd invoices
git init -q -b main
git config commit.gpgsign false
git config core.pager cat
cat > handler.py <<'PY'
from urllib.parse import unquote, unquote_plus


def handler(event, context):
    obj = event["Records"][0]["s3"]["object"]
    return unquote_plus(obj["key"])
PY
commit(){ git add .;git commit -qm "$1"; }
commit 'Read object key'
git tag v1
for area in refunds reports exports imports;do echo "$area" >> modules.txt;commit "Add $area";done
sed -i.bak 's/return unquote_plus/return unquote/' handler.py
rm handler.py.bak
commit 'Simplify key decoding'
for area in orders receipts tax;do echo "$area" >> modules.txt;commit "Add $area";done
git tag v2
git status --short --branch
