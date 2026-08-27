<template>
  <div class="shell" :data-collapsed="collapsed" :data-drawer="drawerOpen">
    <!-- Narrow-viewport bar. The sidebar is off-canvas below 768px, so the
         drawer toggle and the wordmark live here instead. -->
    <header class="topbar">
      <button
        class="iconbtn"
        :aria-label="t('nav.openMenu')"
        :aria-expanded="String(drawerOpen)"
        aria-controls="app-sidebar"
        @click="drawerOpen = !drawerOpen"
      >
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11"/></svg>
      </button>
      <span class="topbar__mark">{{ t('nav.companyName') }}</span>
    </header>

    <div
      class="scrim"
      @click="drawerOpen = false"
      :aria-hidden="String(!drawerOpen)"
    ></div>

    <aside class="side" id="app-sidebar">
      <div class="side__head">
        <div class="side__mark">
          <span class="side__co">{{ t('nav.companyName') }}</span>
          <span class="side__sub vh-rail">{{ t('nav.subtitle') }}</span>
        </div>
        <button
          class="iconbtn side__collapse"
          :aria-label="collapsed ? t('nav.expandNav') : t('nav.collapseNav')"
          :aria-expanded="String(!collapsed)"
          @click="toggleCollapsed"
        >
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path :d="collapsed ? 'M6 3.5 10.5 8 6 12.5' : 'M10 3.5 5.5 8 10 12.5'"/>
          </svg>
        </button>
      </div>

      <nav class="side__nav" :aria-label="t('nav.primary')">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="navlink"
          :aria-current="route.path === item.to ? 'page' : undefined"
          :title="t(item.key)"
        >
          <svg class="navlink__icon" viewBox="0 0 16 16" aria-hidden="true">
            <path v-for="(d, i) in item.paths" :key="i" :d="d"/>
          </svg>
          <span class="navlink__label vh-rail">{{ t(item.key) }}</span>
        </router-link>
      </nav>

      <div class="side__foot">
        <LanguageSwitcher />
        <ProfileMenu
          :tasks="tasks"
          @show-profile-details="showProfileDetails = true"
          @show-tasks="showTasks = true"
        />
      </div>
    </aside>

    <main class="main">
      <FilterBar />
      <div class="main__body">
        <router-view />
      </div>
    </main>

    <ProfileDetailsModal
      :is-open="showProfileDetails"
      @close="showProfileDetails = false"
    />

    <TasksModal
      :is-open="showTasks"
      :tasks="tasks"
      @close="showTasks = false"
      @add-task="addTask"
      @delete-task="deleteTask"
      @toggle-task="toggleTask"
    />
  </div>
</template>

<script>
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { useAuth } from './composables/useAuth'
import { useI18n } from './composables/useI18n'
import FilterBar from './components/FilterBar.vue'
import ProfileMenu from './components/ProfileMenu.vue'
import ProfileDetailsModal from './components/ProfileDetailsModal.vue'
import TasksModal from './components/TasksModal.vue'
import LanguageSwitcher from './components/LanguageSwitcher.vue'

const COLLAPSE_KEY = 'sidebar-collapsed'

// Generated from one place so a route cannot drift out of the nav, and so no
// label can end up hardcoded in one language while its siblings are translated.
const navItems = [
  { to: '/', key: 'nav.overview', paths: ['M2.5 2.5h4v4h-4z', 'M9.5 2.5h4v4h-4z', 'M2.5 9.5h4v4h-4z', 'M9.5 9.5h4v4h-4z'] },
  { to: '/inventory', key: 'nav.inventory', paths: ['M2.5 5.5 8 2.5l5.5 3v5L8 13.5l-5.5-3z', 'M2.5 5.5 8 8.5l5.5-3', 'M8 8.5v5'] },
  { to: '/orders', key: 'nav.orders', paths: ['M4 2.5h8v11H4z', 'M6 6h4', 'M6 8.5h4', 'M6 11h2'] },
  { to: '/spending', key: 'nav.finance', paths: ['M8 2.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11', 'M8 5.5v5', 'M6 7.5h4', 'M6 9.5h4'] },
  { to: '/demand', key: 'nav.demandForecast', paths: ['M2.5 11.5 6 8l2.5 2.5 5-5', 'M10.5 5.5h3v3'] },
  { to: '/reports', key: 'nav.reports', paths: ['M3 13.5V9', 'M6.5 13.5V5.5', 'M10 13.5v-3', 'M13.5 13.5v-7'] },
]

export default {
  name: 'App',
  components: {
    FilterBar,
    ProfileMenu,
    ProfileDetailsModal,
    TasksModal,
    LanguageSwitcher,
  },
  setup() {
    const { currentUser } = useAuth()
    const { t } = useI18n()
    const route = useRoute()
    const showProfileDetails = ref(false)
    const showTasks = ref(false)
    const apiTasks = ref([])

    // Mirrors the localStorage pattern useI18n uses for `app-locale`.
    const collapsed = ref(localStorage.getItem(COLLAPSE_KEY) === 'true')
    const drawerOpen = ref(false)

    const toggleCollapsed = () => {
      collapsed.value = !collapsed.value
      localStorage.setItem(COLLAPSE_KEY, String(collapsed.value))
    }

    // A drawer that survives navigation would cover the page just reached.
    watch(() => route.path, () => { drawerOpen.value = false })

    const onKeydown = (e) => {
      if (e.key === 'Escape') drawerOpen.value = false
    }
    onMounted(() => window.addEventListener('keydown', onKeydown))
    onUnmounted(() => window.removeEventListener('keydown', onKeydown))

    // Merge mock tasks from currentUser with API tasks
    const tasks = computed(() => {
      return [...currentUser.value.tasks, ...apiTasks.value]
    })

    const loadTasks = async () => {
      try {
        apiTasks.value = await api.getTasks()
      } catch (err) {
        console.error('Failed to load tasks:', err)
      }
    }

    const addTask = async (taskData) => {
      try {
        const newTask = await api.createTask(taskData)
        // Add new task to the beginning of the array
        apiTasks.value.unshift(newTask)
      } catch (err) {
        console.error('Failed to add task:', err)
      }
    }

    const deleteTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const isMockTask = currentUser.value.tasks.some(t => t.id === taskId)

        if (isMockTask) {
          // Remove from mock tasks
          const index = currentUser.value.tasks.findIndex(t => t.id === taskId)
          if (index !== -1) {
            currentUser.value.tasks.splice(index, 1)
          }
        } else {
          // Remove from API tasks
          await api.deleteTask(taskId)
          apiTasks.value = apiTasks.value.filter(t => t.id !== taskId)
        }
      } catch (err) {
        console.error('Failed to delete task:', err)
      }
    }

    const toggleTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const mockTask = currentUser.value.tasks.find(t => t.id === taskId)

        if (mockTask) {
          // Toggle mock task status
          mockTask.status = mockTask.status === 'pending' ? 'completed' : 'pending'
        } else {
          // Toggle API task
          const updatedTask = await api.toggleTask(taskId)
          const index = apiTasks.value.findIndex(t => t.id === taskId)
          if (index !== -1) {
            apiTasks.value[index] = updatedTask
          }
        }
      } catch (err) {
        console.error('Failed to toggle task:', err)
      }
    }

    onMounted(loadTasks)

    return {
      t,
      route,
      navItems,
      collapsed,
      drawerOpen,
      toggleCollapsed,
      showProfileDetails,
      showTasks,
      tasks,
      addTask,
      deleteTask,
      toggleTask,
    }
  },
}
</script>

<style>
/* ===================================================================
   Catalyst Components — datasheet precision
   -------------------------------------------------------------------
   Ink is warm graphite, not the cool slate every framework ships.
   Surfaces are true white datasheet stock, not cream.
   One schematic blue carries interaction and nothing else.

   Colour discipline: a *metric* stays ink until it needs attention,
   so anything coloured on screen is genuinely actionable. Categorical
   *status* keeps its colour — a state is signal, decoration is not.
   =================================================================== */
:root {
  --ink: #1a1917;
  --ink-2: #57534c;
  --ink-3: #8a857c;
  --rule: #dfdbd3;
  --rule-2: #efece6;
  --paper: #ffffff;
  --panel: #f7f6f3;

  --accent: #1d4e6f;
  --accent-wash: #eaf0f4;

  --warn: #9a6410;
  --warn-wash: #fbf1de;
  --alert: #a8321e;
  --alert-wash: #fbeae6;
  --ok: #2f6b4f;
  --ok-wash: #e8f0eb;

  /* Categorical series for cost/spend breakdowns. Deliberately separate from
     the signal colours above, so a chart segment can never be mistaken for a
     warning. Printed-ink family: blues into warm bronzes, no violet. */
  --series-1: #1d4e6f;
  --series-2: #6b8f9c;
  --series-3: #8a7b52;
  --series-4: #b0a48c;

  /* 4px base, seven steps. Comfortable end of the range. */
  --s1: 0.25rem;
  --s2: 0.5rem;
  --s3: 0.75rem;
  --s4: 1rem;
  --s5: 1.5rem;
  --s6: 2rem;
  --s7: 3rem;

  /* Three radii, on purpose. */
  --r1: 3px;
  --r2: 6px;
  --r3: 10px;

  --mono: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --sans: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;

  --side-w: 240px;
  --z-side: 80;
  --z-sticky: 90;
  --z-scrim: 1500;
  --z-drawer: 1600;
}

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
  font-family: var(--sans);
  background: var(--panel);
  color: var(--ink);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Every figure aligns down its column, like a printed spec table. */
.mono, table td, table th, .stat-value, .kpi-value {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum' 1;
}

:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: var(--r1);
}

/* ---------- shell ---------- */
.shell {
  display: grid;
  grid-template-columns: var(--side-w) 1fr;
  min-height: 100vh;
  max-height: 100vh;
}

.topbar { display: none; }

.scrim {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(26, 25, 23, 0.4);
  z-index: var(--z-scrim);
}

.side {
  grid-column: 1;
  z-index: var(--z-side);
  display: flex;
  flex-direction: column;
  background: var(--paper);
  border-right: 1px solid var(--rule);
  overflow-y: auto;
  overflow-x: hidden;
}

.side__head {
  display: flex;
  align-items: flex-start;
  gap: var(--s2);
  padding: var(--s5) var(--s4) var(--s4);
  border-bottom: 1px solid var(--rule-2);
}

.side__mark { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }

.side__co {
  font-family: var(--mono);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
  white-space: nowrap;
}

.side__sub {
  font-size: 11px;
  color: var(--ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.iconbtn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  flex: none;
  border: 1px solid var(--rule);
  border-radius: var(--r1);
  background: var(--paper);
  color: var(--ink-2);
  cursor: pointer;
}
.iconbtn:hover { background: var(--panel); color: var(--ink); }
.iconbtn svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }

.side__nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--s4) var(--s3);
  flex: 1;
}

.navlink {
  display: flex;
  align-items: center;
  gap: var(--s3);
  padding: var(--s3) var(--s3);
  border-radius: var(--r2);
  color: var(--ink-2);
  text-decoration: none;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
}
.navlink:hover { background: var(--panel); color: var(--ink); }
.navlink[aria-current='page'] {
  background: var(--accent-wash);
  color: var(--accent);
  font-weight: 600;
}
.navlink__icon { width: 16px; height: 16px; flex: none; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }

.side__foot {
  display: flex;
  flex-direction: column;
  gap: var(--s2);
  padding: var(--s3);
  border-top: 1px solid var(--rule-2);
}

/* ---------- content ---------- */
.main {
  grid-column: 2;
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow-y: auto;      /* main scrolls, the sidebar stays put */
  background: var(--panel);
}

.main__body { padding: var(--s6); flex: 1; }

/* ---------- rail: labels hide, icons stay named ---------- */
/* Visually hidden rather than removed, so the label is still the link's
   accessible name in the rail state. */
.shell[data-collapsed='true'] { --side-w: 64px; }
.shell[data-collapsed='true'] .vh-rail,
.shell[data-collapsed='true'] .side__collapse ~ *,
.shell[data-collapsed='true'] .navlink__label {
  position: absolute;
  width: 1px; height: 1px;
  padding: 0; margin: -1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
  border: 0;
}
.shell[data-collapsed='true'] .side__head { flex-direction: column; align-items: center; }
.shell[data-collapsed='true'] .side__co { font-size: 0; }
.shell[data-collapsed='true'] .side__co::first-letter { font-size: 15px; }
.shell[data-collapsed='true'] .navlink { justify-content: center; padding: var(--s3) 0; }
.shell[data-collapsed='true'] .side__nav { padding: var(--s4) var(--s2); }

@media (max-width: 1199px) {
  /* Rail is automatic here; the manual toggle only governs wide viewports. */
  .shell { --side-w: 64px; }
  .shell .vh-rail, .shell .navlink__label {
    position: absolute; width: 1px; height: 1px;
    padding: 0; margin: -1px; overflow: hidden;
    clip: rect(0 0 0 0); white-space: nowrap; border: 0;
  }
  .side__head { flex-direction: column; align-items: center; }
  .side__co { font-size: 0; }
  .side__co::first-letter { font-size: 15px; }
  .navlink { justify-content: center; padding: var(--s3) 0; }
  .side__nav { padding: var(--s4) var(--s2); }
  .main__body { padding: var(--s5); }
}

@media (max-width: 767px) {
  .shell { grid-template-columns: 1fr; grid-template-rows: auto 1fr; }

  .topbar {
    display: flex;
    align-items: center;
    gap: var(--s3);
    padding: var(--s3) var(--s4);
    background: var(--paper);
    border-bottom: 1px solid var(--rule);
    z-index: var(--z-sticky);
  }
  .topbar__mark { font-family: var(--mono); font-size: 13px; font-weight: 600; }

  .side {
    position: fixed;
    top: 0; bottom: 0; left: 0;
    width: 240px;
    z-index: var(--z-drawer);
    transform: translateX(-100%);
    transition: transform 0.2s ease;
  }
  .shell[data-drawer='true'] .side { transform: none; }
  .shell[data-drawer='true'] .scrim { display: block; }

  /* Inside the drawer the sidebar is full width again, so labels come back. */
  .shell .vh-rail, .shell .navlink__label {
    position: static; width: auto; height: auto;
    margin: 0; overflow: visible; clip: auto;
  }
  .side__head { flex-direction: row; align-items: flex-start; }
  .side__co { font-size: 13px; }
  .navlink { justify-content: flex-start; padding: var(--s3); }
  .side__nav { padding: var(--s4) var(--s3); }

  .main { grid-column: 1; grid-row: 2; }
  .main__body { padding: var(--s4); }
}

@media (prefers-reduced-motion: reduce) {
  .side { transition: none; }
}

/* ===================================================================
   Global component library.
   These class names are a contract: views reference them ~100 times.
   Values are retokenised; names and structure are unchanged.
   =================================================================== */

/* A datasheet header block: title, rule, then the metadata strip that
   FilterBar fills in. */
.page-header { margin-bottom: var(--s5); }

.page-header h2 {
  font-family: var(--mono);
  font-size: 1.375rem;
  font-weight: 600;
  letter-spacing: -0.02em;
  color: var(--ink);
  margin-bottom: var(--s1);
}

.page-header p { color: var(--ink-2); font-size: 0.875rem; }

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--s4);
  margin-bottom: var(--s5);
}

.stat-card {
  background: var(--paper);
  padding: var(--s5);
  border-radius: var(--r3);
  border: 1px solid var(--rule);
}

.stat-label {
  font-family: var(--mono);
  color: var(--ink-3);
  font-size: 11px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-bottom: var(--s3);
}

.stat-value {
  font-size: 1.875rem;
  font-weight: 600;
  color: var(--ink);
  letter-spacing: -0.02em;
}

/* Metrics stay ink unless they need attention. */
.stat-card.warning .stat-value { color: var(--warn); }
.stat-card.danger .stat-value { color: var(--alert); }

.card {
  background: var(--paper);
  border-radius: var(--r3);
  padding: var(--s5);
  border: 1px solid var(--rule);
  margin-bottom: var(--s4);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--s3);
  margin-bottom: var(--s4);
  padding-bottom: var(--s3);
  border-bottom: 1px solid var(--rule-2);
}

.card-title {
  font-family: var(--mono);
  font-size: 0.9375rem;
  font-weight: 600;
  color: var(--ink);
  letter-spacing: -0.01em;
}

.table-container { overflow-x: auto; }

table { width: 100%; border-collapse: collapse; }

thead { border-bottom: 1px solid var(--rule); }

th {
  text-align: left;
  padding: var(--s2) var(--s3);
  font-family: var(--mono);
  font-weight: 500;
  color: var(--ink-3);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  white-space: nowrap;
}

td {
  padding: var(--s3);
  border-top: 1px solid var(--rule-2);
  color: var(--ink-2);
  font-size: 0.8125rem;
}

td strong { color: var(--ink); font-weight: 600; }

tbody tr:hover { background: var(--panel); }

/* Categorical status keeps its colour: a state is signal. */
.badge {
  display: inline-block;
  padding: 3px var(--s2);
  border-radius: var(--r1);
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  white-space: nowrap;
}

.badge.success, .badge.increasing { background: var(--ok-wash); color: var(--ok); }
.badge.warning, .badge.medium { background: var(--warn-wash); color: var(--warn); }
.badge.danger, .badge.decreasing, .badge.high { background: var(--alert-wash); color: var(--alert); }
.badge.info, .badge.low { background: var(--accent-wash); color: var(--accent); }
.badge.stable { background: var(--panel); color: var(--ink-2); }

.loading {
  text-align: center;
  padding: var(--s7);
  color: var(--ink-3);
  font-family: var(--mono);
  font-size: 0.8125rem;
}

.error {
  background: var(--alert-wash);
  border: 1px solid var(--alert);
  color: var(--alert);
  padding: var(--s4);
  border-radius: var(--r2);
  margin: var(--s4) 0;
  font-size: 0.875rem;
}
</style>
