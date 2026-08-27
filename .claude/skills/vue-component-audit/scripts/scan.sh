#!/usr/bin/env bash
# Mechanical scan for the vue-component-audit skill.
# Emits raw signal only. SKILL.md defines how to interpret, rank, and filter it —
# every section here produces false positives by design (better to over-report and
# have the model verify than to silently miss a real finding).
#
# Usage: bash .claude/skills/vue-component-audit/scripts/scan.sh [target-dir]
#        default target: client/src

set -uo pipefail

TARGET="${1:-client/src}"
if [ ! -d "$TARGET" ]; then
  echo "vue-component-audit: no such directory: $TARGET" >&2
  exit 1
fi
cd "$TARGET" || exit 1

VUE=$(find . -name '*.vue' | sort)
if [ -z "$VUE" ]; then
  echo "vue-component-audit: no .vue files under $TARGET" >&2
  exit 1
fi

hdr() { printf '\n=== %s ===\n' "$1"; }
echo "vue-component-audit scan | target: $TARGET | $(echo "$VUE" | wc -l | tr -d ' ') components"

# ---------------------------------------------------------------------------
hdr "1. COMPONENT SIZE (>400 lines = split candidate; >250 = review)"
# shellcheck disable=SC2086
wc -l $VUE | awk '$2 != "total" {print}' | sort -rn \
  | awk '$1 > 250 { printf "%6d  %-45s%s\n", $1, $2, ($1 > 400 ? "  <-- SPLIT CANDIDATE" : "") }'

# ---------------------------------------------------------------------------
hdr "2. CSS SELECTORS DEFINED IN 3+ COMPONENTS (shared-style candidates)"
for f in $VUE; do
  grep -oE '^\.[a-zA-Z][a-zA-Z0-9_-]*' "$f" 2>/dev/null | sort -u | sed "s|\$| ${f}|"
done | awk '
  { count[$1]++; where[$1] = where[$1] " " $2 }
  END { for (s in count) if (count[s] >= 3) printf "%3dx  %-24s%s\n", count[s], s, where[s] }
' | sort -rn

# ---------------------------------------------------------------------------
hdr "3. REPEATED SCAFFOLDING (same structural marker across components)"
for marker in 'Teleport to="body"' 'class="modal-overlay"' 'class="modal-header"' \
              'class="modal-footer"' 'class="close-button"' 'class="info-grid"' \
              'class="summary-card"' 'v-if="loading"' 'v-else-if="error"'; do
  files=$(grep -l -- "$marker" $VUE 2>/dev/null)
  n=$(echo "$files" | grep -c . )
  if [ "$n" -ge 3 ]; then
    printf "%3dx  %-26s %s\n" "$n" "$marker" "$(echo "$files" | tr '\n' ' ')"
  fi
done

# ---------------------------------------------------------------------------
hdr "4. FORMATTING DONE INLINE WHERE A SHARED UTIL EXISTS"
UTILS=$(find . -path ./node_modules -prune -o -name '*.js' -print 2>/dev/null | grep -E 'utils|composables' | sort)
[ -n "$UTILS" ] && echo "shared modules available: $(echo "$UTILS" | tr '\n' ' ')"
for f in $VUE; do
  if grep -qE 'toLocaleString|Intl\.(NumberFormat|DateTimeFormat)' "$f" 2>/dev/null \
     && ! grep -qE "from '.*(utils/currency|utils/format)" "$f" 2>/dev/null; then
    printf "  %-45s %sx inline format call(s), no shared util imported\n" \
      "$f" "$(grep -cE 'toLocaleString|Intl\.(NumberFormat|DateTimeFormat)' "$f")"
  fi
done

# ---------------------------------------------------------------------------
hdr "5. SAME HELPER NAME DEFINED IN 2+ COMPONENTS (hoist to composable/util)"
for f in $VUE; do
  grep -oE '(const|function) +(get|format|translate|calc|is|has|sort|filter)[A-Za-z0-9_]+' "$f" 2>/dev/null \
    | awk '{print $2}' | sort -u | sed "s|\$| ${f}|"
done | awk '
  { count[$1]++; where[$1] = where[$1] " " $2 }
  END { for (n in count) if (count[n] >= 2) printf "%3dx  %-26s%s\n", count[n], n, where[n] }
' | sort -rn

# ---------------------------------------------------------------------------
hdr "6. INDEX USED AS :key (breaks patching on reorder/insert/delete)"
grep -rn --include='*.vue' -E ':key="(index|i|idx|_i)"' . 2>/dev/null

# ---------------------------------------------------------------------------
hdr "7. UNCACHED ARRAY WORK IN TEMPLATES (computed candidates)"
echo "(i18n helpers t/tc/te/d/n excluded — calling those per render is idiomatic)"
for f in $VUE; do
  grep -oE '\{\{ *[a-zA-Z_][a-zA-Z0-9_]*\(' "$f" 2>/dev/null \
    | sed -E 's/\{\{ *//; s/\(//' \
    | grep -vxE '(t|tc|te|d|n)' \
    | sort | uniq -c \
    | while read -r count name; do
        # sed -nE, not -n: BSD/macOS sed has no \| alternation in BRE.
        if grep -qE "(const|function) +${name}[ =(]" "$f" 2>/dev/null &&
           sed -nE "/(const|function) +${name}[ =(]/,/^ *\}/p" "$f" 2>/dev/null \
             | grep -qE '\.(filter|reduce|map|sort|find|flatMap|forEach)\('; then
          printf "  %-42s %2sx  %s()  <-- scans an array on every re-render\n" "$f" "$count" "$name"
        fi
      done
done

# ---------------------------------------------------------------------------
hdr "8. ROUTE-LEVEL CODE SPLITTING"
ROUTER=$(grep -rl 'createRouter' --include='*.js' . 2>/dev/null | head -1)
if [ -z "$ROUTER" ]; then
  echo "  no createRouter found — skipped"
elif grep -q '() => import' "$ROUTER" 2>/dev/null; then
  echo "  OK: lazy-loaded routes present in $ROUTER"
else
  echo "  All routes statically imported in $ROUTER — every view ships in the initial bundle:"
  grep -nE "^import [A-Z][A-Za-z]* from '\./views/" "$ROUTER" | sed 's/^/    /'
fi

# ---------------------------------------------------------------------------
hdr "9. WATCHERS (look for refetch-on-every-filter and deep:true)"
grep -rn --include='*.vue' -E 'watch\(|watchEffect\(|deep: *true' . 2>/dev/null | sed 's/^/  /'

# ---------------------------------------------------------------------------
hdr "10. RENDER-CHURN SMELLS"
printf "  v-if + v-for on the same element (v-if runs per item):\n"
grep -rn --include='*.vue' -E '<[^>]*v-for=[^>]*v-if=|<[^>]*v-if=[^>]*v-for=' . 2>/dev/null | sed 's/^/    /'
printf "  inline object literals in bindings (new identity each render):\n"
grep -rc --include='*.vue' -E ':(style|class)="\{' . 2>/dev/null | grep -v ':0$' | sed 's/^/    /'

echo
echo "scan complete — now read the flagged files before reporting anything."
