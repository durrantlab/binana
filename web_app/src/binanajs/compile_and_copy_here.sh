#!/usr/bin/env bash

# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

# Kept so that either directory can serve as the entry point. The real work,
# including copying the compiled library here, is done by javascript/compile.sh.
# See that script for how to point it at a Transcrypt installation.

set -euo pipefail

cd "$(dirname "$0")"
exec ../../../javascript/compile.sh
