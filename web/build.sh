#!/bin/sh
# Packs Paper Trail for the browser into site/. It is the same Python code, run by Pyodide.
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

python3 -m pip install --quiet --no-compile --no-warn-conflicts --target "$work" -r requirements.txt tzdata
cp -r config reports web/browser.py "$work"

# Translations, maps and other databases are most of Django's size, and nothing here uses them.
find "$work" -name '*.so' -delete
find "$work/django" \( -name '*.mo' -o -name '*.po' \) ! -path '*/locale/en/*' -delete
rm -rf "$work"/bin "$work"/django/contrib/gis "$work"/django/contrib/postgres "$work"/django/contrib/admin/static

mkdir -p site/static
cp web/preview.png site
cp -r reports/static/reports site/static
cp web/index.html web/style.css web/page.js web/worker.js site
PYTHONPATH="$work" python3 -c 'import browser, json; print(json.loads(browser.answer("GET", "/", ""))["html"])' > site/first.html
rm -f site/app.zip
(cd "$work" && python3 -m zipfile -c "$OLDPWD/site/app.zip" ./*)
echo "Done. Try it with: python3 -m http.server --directory site"
