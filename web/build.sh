#!/bin/sh
# Packs Paper Trail for the browser into site/. It is the same Python code, run by Pyodide.
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

python3 -m pip install --quiet --no-compile --no-warn-conflicts --target "$work" -r requirements.txt tzdata
cp -r config reports web/browser.py "$work"

# Translations, maps, time zones and other databases are most of Django's size, and nothing here uses them.
find "$work" -name '*.so' -delete
find "$work/django" \( -name '*.mo' -o -name '*.po' \) ! -path '*/locale/en/*' -delete
find "$work/django/conf/locale" -mindepth 1 -maxdepth 1 -type d ! -name en -exec rm -r {} +
find "$work/tzdata/zoneinfo" -type f ! -name UTC ! -name '*.py' -delete
rm -rf "$work"/bin "$work"/*.dist-info/RECORD "$work"/django/contrib/admin/static
(cd "$work/django" && rm -r contrib/gis contrib/postgres db/backends/mysql db/backends/oracle db/backends/postgresql)

mkdir -p site/static
cp -r reports/static/reports site/static
cp web/index.html web/style.css web/page.js web/worker.js site
date -u +%Y-%m-%dT%H:%M:%S+00:00 > "$work/built.txt"
PYTHONPATH="$work" python3 -c 'import browser, json; print(json.dumps(browser.pages()))' > site/pages.json

# Compiled files save seconds at the start. They only fit the Python that made them, and Pyodide runs 3.14.
python3 -m compileall -q --invalidation-mode unchecked-hash "$work"
rm -f site/app.zip site/first.html
(cd "$work" && python3 -m zipfile -c "$OLDPWD/site/app.zip" ./*)
echo "Done. Try it with: python3 -m http.server --directory site"
