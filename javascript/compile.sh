#!/usr/bin/env bash

# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

# Compiles the Python library to JavaScript and installs the result in ./lib/,
# then copies it into the web app. Nothing already on disk is replaced until the
# compile has succeeded, so a failed run leaves the committed library intact.

set -euo pipefail

cd "$(dirname "$0")"

# Transcrypt pins itself to a specific CPython version (3.9, as of release
# 3.9.5), so it usually lives in an environment of its own. BINANA_TRANSCRYPT
# names its executable there; otherwise whatever is on the PATH is used.
TRANSCRYPT="${BINANA_TRANSCRYPT:-transcrypt}"

if ! command -v "$TRANSCRYPT" > /dev/null 2>&1; then
    echo "Error: transcrypt not found." >&2
    echo "" >&2
    echo "Install it in a Python 3.9 environment:" >&2
    echo "    conda env create -f ../python/tests/environment.transcrypt.yml" >&2
    echo "" >&2
    echo "Then either activate that environment, or point this script at it:" >&2
    echo "    BINANA_TRANSCRYPT=/path/to/transcrypt ./compile.sh" >&2
    exit 1
fi

# The compiled library is formatted with Prettier (see below), which runs
# through npx. Checked now so a missing Node.js fails before the compile rather
# than after it.
if ! command -v npx > /dev/null 2>&1; then
    echo "Error: npx not found. Install Node.js, which provides it." >&2
    exit 1
fi

TARGET_DIR="../python/__target__"

echo "Compiling with $TRANSCRYPT ..."
rm -rf "$TARGET_DIR"
(
    cd ../python/
    # The module is named without its .py extension because Transcrypt
    # resolves the argument like an import: "binana" finds the package's
    # __init__.py. Minification is off so that the generated library stays
    # readable: it is committed, so a rebuild should produce a diff a person
    # can review. The web app minifies during its own build anyway.
    "$TRANSCRYPT" --build --ecom --nomin --verbose binana
)

if [ ! -d "$TARGET_DIR" ]; then
    echo "Error: transcrypt reported success but produced no output." >&2
    exit 1
fi

# Normalize two things Transcrypt varies between runs, so that a rebuild of
# unchanged source produces no diff at all. The library is committed, so
# without this every rebuild dirties files regardless of whether the generated
# code changed, which hides the changes that matter.
#
#   - The build timestamp at the top of every module.
#   - The order of the names in each module's export list, which Transcrypt
#     emits unsorted and in a different order from run to run.
#
# LC_ALL=C keeps the sort order the same whatever locale the builder uses.
for module in "$TARGET_DIR"/*.js; do
    sed "s|^// Transcrypt'ed from Python, .*|// Transcrypt'ed from Python|" \
        "$module" |
        LC_ALL=C awk '
            /^export \{[^}]*\};$/ {
                names = $0
                sub(/^export \{/, "", names)
                sub(/\};$/, "", names)
                count = split(names, name, ", ")
                for (i = 2; i <= count; i++) {
                    key = name[i]
                    j = i - 1
                    while (j >= 1 && name[j] > key) {
                        name[j + 1] = name[j]
                        j--
                    }
                    name[j + 1] = key
                }
                sorted = name[1]
                for (i = 2; i <= count; i++) sorted = sorted ", " name[i]
                print "export {" sorted "};"
                next
            }
            { print }
        ' > "$module.tmp"
    mv "$module.tmp" "$module"
done

# Add the license notice to each compiled module.
for module in "$TARGET_DIR"/binana*.js; do
    cat ./src_aux/license_info.txt "$module" > "$module.tmp"
    mv "$module.tmp" "$module"
done

# Format every module with Prettier's defaults, the layout the committed library
# has always had, so a rebuild's diff shows only what changed in the generated
# code. This must follow the export sorting above, which matches Transcrypt's
# single-line export statement. The version is pinned and any local Prettier
# config or .editorconfig is ignored, so the layout does not depend on who
# builds. Prettier runs from inside the target directory because, given paths
# outside its working directory, it can skip every file and still exit 0.
PRETTIER_VERSION="3.7.4"
echo "Formatting with Prettier $PRETTIER_VERSION ..."
(
    cd "$TARGET_DIR"
    npx --yes "prettier@$PRETTIER_VERSION" --no-config --no-editorconfig \
        --log-level warn --write '*.js'
)

# Transcrypt indents the modules it generates with tabs, and Prettier's defaults
# never do, so a tab-indented line means a module went unformatted.
unformatted=$(grep -l $'^\t' "$TARGET_DIR"/*.js || true)
if [ -n "$unformatted" ]; then
    echo "Error: Prettier left these modules unformatted:" >&2
    echo "$unformatted" >&2
    exit 1
fi

# Only now replace the committed library.
echo "Installing into ./lib/ ..."
rm -rf ./lib/
mv "$TARGET_DIR" ./lib
cp ./src_aux/* ./lib/

# Transcrypt's own bookkeeping file records the absolute paths of the machine
# that built it, so committing it guarantees a conflict for anyone else who
# rebuilds. Nothing imports it.
rm -f ./lib/binana.project

# Keep the web app's copy in step, so the two cannot drift apart. Filenames
# match between builds, so copying over the top leaves nothing stale.
WEB_APP_DIR="../web_app/src/binanajs"
if [ -d "$WEB_APP_DIR" ]; then
    echo "Copying into $WEB_APP_DIR ..."
    cp ./lib/* "$WEB_APP_DIR"/
fi

# The web app's parameter defaults come from here rather than being restated in
# its source, so that the two cannot drift apart. A generated TypeScript file,
# not an import of the transpiled module: the Transcrypt runtime assigns its
# methods onto Array.prototype, which makes them enumerable and breaks every
# for...in loop over an array in the app.
DEFAULTS_TS="../web_app/src/DefaultParams.generated.ts"
if [ -d "../web_app/src" ]; then
    echo "Writing $DEFAULTS_TS ..."
    PYTHON="${BINANA_PYTHON:-python3}"
    if ! "$PYTHON" -c "import sys" >/dev/null 2>&1; then
        echo "Error: no Python found. Set BINANA_PYTHON to one." >&2
        exit 1
    fi
    "$PYTHON" - "$DEFAULTS_TS" <<'PYEOF'
import sys

# compile.sh runs from the javascript directory, so the package is one level up.
sys.path.insert(0, "../python")

from binana.interactions import default_params

lines = [
    "// Generated by javascript/compile.sh from",
    "// python/binana/interactions/default_params.py. Do not edit: rebuild the",
    "// JavaScript instead. The web app reads its parameter defaults from here so",
    "// that they cannot drift from the library's.",
    "",
]
for name in sorted(dir(default_params)):
    if name.startswith("_") or name != name.upper():
        continue
    value = getattr(default_params, name)
    if isinstance(value, bool):
        lines.append("export const " + name + " = " + ("true" if value else "false") + ";")
    elif isinstance(value, float):
        lines.append("export const " + name + " = " + repr(value) + ";")
    elif isinstance(value, int):
        lines.append("export const " + name + " = " + str(value) + ";")
    else:
        lines.append('export const ' + name + ' = "' + str(value) + '";')

with open(sys.argv[1], "w") as handle:
    handle.write("\n".join(lines) + "\n")
PYEOF
fi

echo ""
echo "Done. Verify with:"
echo "    cd ../python && BINANA_TRANSCRYPT=$TRANSCRYPT pytest tests/test_transpile.py"

# For debugging
# rm ./lib/*.ipynb
# ln -s $(realpath ./src_aux/*.ipynb) ./lib/
