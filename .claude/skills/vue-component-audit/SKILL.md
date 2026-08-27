---
name: vue-component-audit
description: Analyzes Vue 3 component structure and suggests performance and code-reuse optimizations. Use this skill when asked to audit, analyze, or optimize Vue components, find frontend duplication, reduce component size, improve render performance, extract shared components or composables, or review client/src structure before a refactor.
---

# Vue Component Audit

Produces a **prioritized, evidence-backed list of optimization opportunities** for the
Vue 3 frontend in `client/src`. Analysis first, edits only on request.

## What this skill is and isn't

| Does | Doesn't |
| --- | --- |
| Scan structure, rank findings by impact/effort, cite `file:line` | Apply changes unless the user asks |
| Reject its own false positives by reading the code | Trust the scan output verbatim |
| Recommend refactors with a named seam | Recommend "split this, it's big" with no seam |
| Flag measured or structural cost | Chase micro-optimizations with no evidence |

Related but different: `/optimize` (repo-wide dead-code removal, frontend + backend)
and `code-reviewer` (correctness of new code). This skill is structural, frontend-only,
and applies to code that already works.

## Workflow

### Step 1 — Mechanical scan

```bash
bash .claude/skills/vue-component-audit/scripts/scan.sh          # defaults to client/src
bash .claude/skills/vue-component-audit/scripts/scan.sh path/to/dir
```

Ten checks, described in the catalog below. The script **deliberately over-reports** —
it is grep, it has no idea what the code means. Its output is a worklist, never a finding.

If you write additional greps by hand, quote the glob: `grep -r --include='*.vue'`.
Unquoted `--include=*.vue` is expanded by zsh before grep sees it and the command dies
with `no matches found`.

### Step 2 — Verify every hit (mandatory)

Read the actual code behind each flagged line before it earns a place in the report.
Drop anything you can't defend. Known false-positive classes:

- **`.map()` on a fixed-size array is not an array scan.** `PurchaseOrderModal.vue:337`
  does `dateString.split('-').map(Number)` — three elements, inside `formatDate`. Section 7
  flags it; reject it.
- **Shared CSS class names are not always shared styling.** Two components both defining
  `.item-name` may have independently arrived at the name with different rules. Diff the
  declarations before calling it duplication.
- **Repeated i18n calls are idiomatic.** `t()` accounts for 177 of ~255 template calls
  here. Never flag them; section 7 already excludes them.
- **A same-named helper may be legitimately different.** `getStockStatus` exists in both
  `Inventory.vue` and `InventoryDetailModal.vue` — one takes an item argument, one closes
  over a prop. Still worth unifying, but say so accurately.
- **Size alone is not a defect.** A 400-line component with one coherent job is fine.

### Step 3 — Rank

Score each surviving finding on **impact** (what breaks or slows, and for whom) and
**effort** (files touched, regression surface). Report high-impact first; within a tier,
cheapest first.

Judgment rules:

- **Rule of three.** Two occurrences is a coincidence, three is a pattern. Don't propose
  an abstraction for a second occurrence.
- **Extract along a shared contract, not a shared shape.** Seven modals with identical
  overlay/header/footer markup, transition classes, and Teleport share a *contract* — worth
  a `BaseModal`. Two views whose CSS happens to overlap don't.
- **Name the seam when proposing a split.** "Extract the SVG chart block
  (`Dashboard.vue:200-340`) into `<TrendChart>`" is actionable; "Dashboard is too big" isn't.
- **Correctness-adjacent findings outrank speed.** An index `:key` is a latent bug, not a
  slow render; rank it above a wasted array scan.
- **Quantify or drop.** If you can't say what a change saves — a request avoided, N array
  scans per render, ~KB off the initial bundle — it probably isn't worth reporting.

### Step 4 — Report

```markdown
## Vue Component Audit — <N> components, <M> findings

| # | Finding | Type | Impact | Effort |
|---|---------|------|--------|--------|
| 1 | ...     | Reuse | High  | Medium |

### 1. <Finding> — <Type>, <Impact> impact
**Evidence:** `client/src/components/Foo.vue:12`, `Bar.vue:44` (+3 more)
**Why it matters:** <concrete cost — bug risk, wasted work, bundle weight>
**Fix:** <specific change, naming new files/props/events>
**Effort:** <files touched, regression risk>
```

Close with what you checked and found clean — a short "no findings for X" list tells the
user the audit had coverage.

### Step 5 — Apply (only if asked)

Don't edit as part of the audit. If the user picks findings to implement:

- **Any `.vue` create-or-significantly-modify goes to `vue-expert`** (mandatory project
  rule in CLAUDE.md). Hand it the specific finding, the file:line evidence, and the fix.
- `.js` files under `composables/` and `utils/` you may edit directly.
- One atomic commit per finding — never bundle an extraction with an unrelated fix.
- Verify with `/test`, and with Playwright MCP against `http://localhost:3000` for
  anything that changes rendering.

## Detection catalog

Each section of `scan.sh` maps to one entry.

### 1. Component size
**Signal:** >400 lines. **Why:** oversized components hide seams, re-render as one unit,
and can't be reused. **Fix:** extract a repeated sub-block or a self-contained visual
(chart, table, card grid) into its own component. Move data-loading into a composable so
the component is presentational. Only if you can name the seam.

### 2. CSS selectors in 3+ components
**Why:** scoped duplicates drift — one gets a padding fix, six don't. Also pure bundle
weight. **Fix:** promote genuinely shared classes to the global styles in `App.vue`, or
into the base component that owns the markup. Diff declarations first (Step 2).

### 3. Repeated scaffolding
**Signal:** same structural marker (`Teleport to="body"`, `modal-overlay`, `v-if="loading"`)
across 3+ components. **Why:** the strongest reuse signal there is — identical structure
means an unextracted component. **Fix:** a base component with slots
(`<BaseModal>` with `header`/`body`/`footer`), or a composable for repeated
loading/error/fetch logic.

### 4. Inline formatting bypassing a shared util
**Why:** `utils/currency.js` already centralizes currency and JPY conversion; components
calling `toLocaleString` directly silently opt out of it — a real i18n bug, not just
duplication. **Fix:** import `formatCurrency` / `formatCurrencyWithDecimals`. Check whether
the component needs the currency from `useI18n` too.

### 5. Same helper defined in 2+ components
**Why:** divergent copies of one behavior. **Fix:** hoist to `utils/` (pure) or
`composables/` (needs reactive state). `formatDate` appearing in seven components is the
canonical case here — one `utils/date.js` export.

### 6. Index as `:key`
**Why:** a correctness bug, not a perf nit. Keying by position makes Vue patch the wrong
nodes when the list reorders, inserts, or deletes — stale content, wrong component state,
lost input focus. **Fix:** key by a stable identity (`sku`, `id`, `month`, `order_number`).
If the item genuinely has no identity and the list is immutable, say so and leave it.

### 7. Uncached array work in templates
**Why:** a function called in a template re-runs on every re-render; `computed` caches
until a dependency changes. Cost scales with array size × call count. `Orders.vue:14-26`
calls `getOrdersByStatus()` four times, each a full `orders` scan, for four stat tiles.
**Fix:** one `computed` returning the grouped counts (a single pass instead of four).
Only flag real scans (see Step 2).

### 8. Route-level code splitting
**Why:** static imports in `main.js` put every view in the initial bundle — a user landing
on `/inventory` still downloads Dashboard, Spending, and Reports. **Fix:**
`{ path: '/inventory', component: () => import('./views/Inventory.vue') }`. Cheap,
mechanical, safe, and usually the highest impact-to-effort finding available.

### 9. Watchers
**Why:** near-identical `watch([filters], () => refetch())` in six views is duplication,
and each independent watcher means one request per view per filter change. `deep: true`
on a large object re-traverses it on every mutation. **Fix:** a `useFilteredData(fetcher)`
composable owning the watch-plus-refetch cycle. Note that `Spending.vue:374` watches with
an empty body — dead code, flag separately.

### 10. Render-churn smells
**`v-if` + `v-for` on one element:** in Vue 3 this is a compile error in most cases and a
per-item condition otherwise — move the `v-if` to a wrapper `<template>` or filter in a
`computed`. **Inline `:style="{...}"` / `:class="{...}"`:** allocates a new object each
render. Low priority — only report where it sits inside a `v-for` over a large list.

## Guardrails

- Cite `file:line` for every finding. No evidence, no finding.
- Say "no findings" when there are none. A padded audit is worse than a short one.
- Don't propose `v-once`, `shallowRef`, `v-memo`, or virtual scrolling without a list size
  that justifies them. This app's mock data is small; most such advice is noise here.
- Don't touch `server/`, `server/data/*.json`, or build config — frontend structure only.
- Respect the project's existing patterns: Composition API, scoped CSS, custom SVG charts,
  no emojis in UI, unique `v-for` keys, no month filter on inventory.
- Report cost honestly. If a refactor touches seven files to save a few hundred bytes,
  put that in the Effort column and let the user decide.
