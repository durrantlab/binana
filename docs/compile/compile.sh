#!/usr/bin/env bash

# Builds the HTML documentation into ../docs/. Nothing already there is
# replaced until the build has succeeded, so a failed run leaves the previous
# documentation intact rather than deleting it or installing stale output.

set -euo pipefail

cd "$(dirname "$0")"

# Sphinx and myst-parser can live in an environment of their own.
# BINANA_DOCS_PYTHON names that environment's Python; otherwise whatever
# python is on the PATH is used.
PYTHON="${BINANA_DOCS_PYTHON:-python}"

if ! "$PYTHON" -c "import sphinx, myst_parser" > /dev/null 2>&1; then
    echo "Error: $PYTHON cannot import sphinx and myst_parser." >&2
    echo "" >&2
    echo "Install them, for example:" >&2
    echo "    $PYTHON -m pip install sphinx myst-parser" >&2
    echo "" >&2
    echo "Or point this script at a Python that has them:" >&2
    echo "    BINANA_DOCS_PYTHON=<environment>/bin/python ./compile.sh" >&2
    exit 1
fi

# Clean up previous builds. _build is cleared too, so that output from an
# earlier run can never be mistaken for this one's.
rm -rf _rst _build

# First, convert python source code to rst
mkdir _rst
"$PYTHON" -m sphinx.ext.apidoc --module-first -f -o _rst/ ../../python/binana/

# Copy COMMAND_LINE_USE.md here.
cp ../../python/COMMAND_LINE_USE.md ./COMMAND_LINE_USE.md

# Copy example python notebook
cp ../../python/example/Examples.ipynb.md ./Examples.ipynb.md

# Copy repo contents directory
cp ../../README.md ./README.md

# Copy interactions
cp ../../INTERACTIONS.md ./INTERACTIONS.md

# Equivalent to "make html" with Sphinx's standard Makefile, which is not
# needed as a result.
"$PYTHON" -m sphinx -M html . _build

if [ ! -f _build/html/index.html ]; then
    echo "Error: Sphinx reported success but produced no index.html." >&2
    exit 1
fi

# Only now replace the previous documentation.
rm -rf ../docs
mv _build/html ../docs

# Tweak the styles a bit
echo >> ../docs/_static/bizstyle.css
echo ".field-name {min-width:90px;}" >> ../docs/_static/bizstyle.css
echo ".field-body {padding-left:10px !important;}" >> ../docs/_static/bizstyle.css
echo "[id^=\"3dmol\"] {display: none;}" >> ../docs/_static/bizstyle.css
