<template>
  <div class="tscale" :class="`is-${state}`">
    <div class="tscale__track" role="img" :aria-label="ariaLabel">
      <div class="tscale__fill" :style="{ width: fillPct + '%' }"></div>
      <div
        v-if="showMark"
        class="tscale__mark"
        :style="{ left: markPct + '%' }"
      ></div>
    </div>
    <div v-if="caption" class="tscale__caption">
      <span class="tscale__ref" v-if="showMark">{{ refLabel }}</span>
      <span class="tscale__state">{{ stateLabel }}</span>
    </div>
  </div>
</template>

<script>
import { computed } from 'vue'

/**
 * The signature primitive: a value shown against a reference point, so status
 * reads as a position rather than a coloured word.
 *
 * Three uses across the app, all from real data:
 *   KPI card       value vs goal            (higher is better)
 *   Backlog row    available vs needed      (higher is better)
 *   Stock level    on hand vs reorder point (higher is better)
 *
 * Colour is spent only when the value is at or below its reference. A healthy
 * figure stays ink, so anything coloured on screen genuinely needs attention.
 */
export default {
  name: 'ThresholdScale',
  props: {
    value: { type: Number, required: true },
    reference: { type: Number, default: null },
    // Ceiling of the scale. Defaults to comfortably above both value and
    // reference so a healthy figure does not peg the bar at 100%.
    max: { type: Number, default: null },
    refLabel: { type: String, default: '' },
    stateLabel: { type: String, default: '' },
    caption: { type: Boolean, default: true },
    // Set false when crossing below the reference is the desired outcome
    // (e.g. average processing time against a target).
    higherIsBetter: { type: Boolean, default: true },
  },
  setup(props) {
    const ceiling = computed(() => {
      if (props.max !== null && props.max > 0) return props.max
      const ref = props.reference || 0
      // 1.35x headroom keeps the reference mark visibly inside the track.
      return Math.max(props.value, ref * 1.35, 1)
    })

    const clamp = (n) => Math.max(0, Math.min(100, n))
    const fillPct = computed(() => clamp((props.value / ceiling.value) * 100))
    const markPct = computed(() =>
      props.reference === null ? 0 : clamp((props.reference / ceiling.value) * 100)
    )
    const showMark = computed(() => props.reference !== null && props.reference > 0)

    const state = computed(() => {
      if (!showMark.value) return 'plain'
      const ratio = props.value / props.reference
      const good = props.higherIsBetter ? ratio >= 1 : ratio <= 1
      if (good) return 'ok'
      // Within 15% of the reference is worth a warning, past that an alert.
      const margin = props.higherIsBetter ? ratio >= 0.85 : ratio <= 1.15
      return margin ? 'warn' : 'alert'
    })

    const ariaLabel = computed(() => {
      const base = `${props.value}`
      if (!showMark.value) return base
      return `${base}, reference ${props.reference}, ${state.value}`
    })

    return { fillPct, markPct, showMark, state, ariaLabel }
  },
}
</script>

<style scoped>
.tscale {
  display: flex;
  flex-direction: column;
  gap: var(--s1);
}

.tscale__track {
  position: relative;
  height: 6px;
  background: var(--rule-2);
  border-radius: var(--r1);
  overflow: hidden;
}

.tscale__fill {
  height: 100%;
  border-radius: var(--r1);
  background: var(--ink-3);
  transition: width 0.25s ease;
}

/* Healthy figures stay ink. Colour means attention is needed. */
.is-warn .tscale__fill { background: var(--warn); }
.is-alert .tscale__fill { background: var(--alert); }

.tscale__mark {
  position: absolute;
  top: -2px;
  bottom: -2px;
  width: 2px;
  background: var(--ink);
  transform: translateX(-1px);
}

.tscale__caption {
  display: flex;
  justify-content: space-between;
  gap: var(--s2);
  font-family: var(--mono);
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--ink-3);
}

.tscale__state { font-weight: 500; }
.is-warn  .tscale__state { color: var(--warn); }
.is-alert .tscale__state { color: var(--alert); }

@media (prefers-reduced-motion: reduce) {
  .tscale__fill { transition: none; }
}
</style>
