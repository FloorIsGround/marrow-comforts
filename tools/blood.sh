#!/usr/bin/env bash
# Compile in a fresh workspace. The SDK tree stays read-only.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
: "${MARROW_SDK:?Set MARROW_SDK to the Marrow 0.3.26 SDK}"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"
{
    echo 'Workspace { members: ['
    for module in core/abi_vtable core/bcfg core/math core/pack core/prim core/wire engine/theme game/ai game/combat game/content game/resource sdk; do
        mkdir -p "packages/$(dirname "$module")"
        cp -R "$MARROW_SDK/packages/$module" "packages/$module"
        printf '"packages/%s",\n' "$module"
    done
    echo '"mod"] }'
} >workspace.blood
mkdir mod
cp -R "$root"/mod/{*.blood,src} mod/
sed -i 's@"marrow.blood"@"mod/marrow.blood"@' mod/package.blood
db="${BLOOD_DB:-$scratch/db}"
blood check comforts --db "$db"
if [[ "${CHECK_ONLY:-0}" != 1 ]]; then
    blood lint comforts --db "$db"
    blood test comforts --db "$db" "$@"
fi
