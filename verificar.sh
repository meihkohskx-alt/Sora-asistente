#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -x .venv/bin/python || ! -d visor/node_modules ]]; then
    echo 'Prepara .venv y visor/node_modules según CONTRIBUTING.md.' >&2
    exit 1
fi
perfil=$(mktemp -d)
trap 'rm -rf -- "$perfil"' EXIT
bash -n instalar.sh
for prueba in test_sora 'discover -s tests'; do
    read -ra argumentos <<< "$prueba"
    env -i PATH="$PATH" LANG=C.UTF-8 HOME="$perfil" PYTHONDONTWRITEBYTECODE=1 \
        XDG_CONFIG_HOME="$perfil/config" XDG_DATA_HOME="$perfil/data" XDG_CACHE_HOME="$perfil/cache" \
        .venv/bin/python -m unittest "${argumentos[@]}"
done
.venv/bin/python -m pip check
node visor/prueba-arkit.mjs
node visor/prueba-baile.mjs
