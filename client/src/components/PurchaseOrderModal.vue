<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">
              {{ isCreateMode ? 'Create Purchase Order' : 'Purchase Order' }}
            </h3>
            <button class="close-button" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="item-header">
              <div class="item-title-section">
                <h4 class="item-name">{{ translateProductName(backlogItem.item_name) }}</h4>
                <div class="item-meta">
                  <span class="item-sku">{{ backlogItem.item_sku }}</span>
                  <span class="item-order">{{ backlogItem.order_id }}</span>
                </div>
              </div>
              <span class="shortage-chip">{{ shortage }} units short</span>
            </div>

            <!-- Create: raise a new order against this shortage -->
            <form v-if="isCreateMode" class="po-form" @submit.prevent="submit">
              <div class="field">
                <label class="field-label" for="po-supplier">Supplier</label>
                <input
                  id="po-supplier"
                  v-model.trim="form.supplier_name"
                  class="field-input"
                  type="text"
                  placeholder="e.g. FilterMax Inc"
                  required
                />
              </div>

              <div class="field-row">
                <div class="field">
                  <label class="field-label" for="po-quantity">Quantity</label>
                  <input
                    id="po-quantity"
                    v-model.number="form.quantity"
                    class="field-input"
                    type="number"
                    min="1"
                    required
                  />
                </div>

                <div class="field">
                  <label class="field-label" for="po-unit-cost">Unit Cost</label>
                  <input
                    id="po-unit-cost"
                    v-model.number="form.unit_cost"
                    class="field-input"
                    type="number"
                    min="0"
                    step="0.01"
                    required
                  />
                </div>
              </div>

              <div class="field">
                <label class="field-label" for="po-delivery">Expected Delivery</label>
                <input
                  id="po-delivery"
                  v-model="form.expected_delivery_date"
                  class="field-input"
                  type="date"
                  required
                />
              </div>

              <div class="field">
                <label class="field-label" for="po-notes">Notes</label>
                <textarea
                  id="po-notes"
                  v-model.trim="form.notes"
                  class="field-input"
                  rows="2"
                  placeholder="Optional"
                ></textarea>
              </div>

              <div class="total-line">
                <span class="total-label">Order Total</span>
                <span class="total-value">{{ money(orderTotal) }}</span>
              </div>

              <div v-if="error" class="form-error">{{ error }}</div>
            </form>

            <!-- View: show the order already raised against this shortage -->
            <div v-else>
              <div v-if="loading" class="state-message">Loading purchase order...</div>
              <div v-else-if="error" class="form-error">{{ error }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">PO Number</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Status</div>
                  <div class="info-value">
                    <span class="status-chip">{{ purchaseOrder.status }}</span>
                  </div>
                </div>
                <div class="info-item">
                  <div class="info-label">Supplier</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Quantity</div>
                  <div class="info-value">{{ purchaseOrder.quantity }} units</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Unit Cost</div>
                  <div class="info-value">{{ unitMoney(purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Order Total</div>
                  <div class="info-value">
                    {{ money(purchaseOrder.quantity * purchaseOrder.unit_cost) }}
                  </div>
                </div>
                <div class="info-item">
                  <div class="info-label">Created</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Expected Delivery</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div v-if="purchaseOrder.notes" class="info-item full-width">
                  <div class="info-label">Notes</div>
                  <div class="info-value">{{ purchaseOrder.notes }}</div>
                </div>
              </div>
              <div v-else class="state-message">
                No purchase order has been raised for this shortage.
              </div>
            </div>
          </div>

          <div class="modal-footer">
            <button class="btn-secondary" @click="close">
              {{ isCreateMode ? 'Cancel' : 'Close' }}
            </button>
            <button
              v-if="isCreateMode"
              class="btn-primary"
              :disabled="submitting"
              @click="submit"
            >
              {{ submitting ? 'Creating...' : 'Create Purchase Order' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const { translateProductName, currentCurrency } = useI18n()

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  backlogItem: {
    type: Object,
    default: null
  },
  mode: {
    type: String,
    default: 'create'
  }
})

const emit = defineEmits(['close', 'po-created'])

const submitting = ref(false)
const loading = ref(false)
const error = ref(null)
const purchaseOrder = ref(null)

const form = reactive({
  supplier_name: '',
  quantity: 0,
  unit_cost: 0,
  expected_delivery_date: '',
  notes: ''
})

const isCreateMode = computed(() => props.mode === 'create')

const shortage = computed(() => {
  if (!props.backlogItem) return 0
  return props.backlogItem.quantity_needed - props.backlogItem.quantity_available
})

const orderTotal = computed(() => {
  const quantity = Number(form.quantity) || 0
  const unitCost = Number(form.unit_cost) || 0
  return quantity * unitCost
})

const money = (amount) => formatCurrency(amount, currentCurrency.value)

// Unit costs run to cents, so they need the decimals the rounded helper drops.
const unitMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

// Default the delivery date two weeks out - far enough to be plausible for a
// restock, near enough that the user usually just accepts it. Formatted from
// the local parts, since toISOString() would shift the day across a timezone.
const defaultDeliveryDate = () => {
  const date = new Date()
  date.setDate(date.getDate() + 14)

  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

const resetForm = () => {
  form.supplier_name = ''
  form.quantity = shortage.value > 0 ? shortage.value : 1
  form.unit_cost = 0
  form.expected_delivery_date = defaultDeliveryDate()
  form.notes = ''
}

const loadPurchaseOrder = async () => {
  // The freshly created order is handed down on the item, so only reach for the
  // API when the page has been reloaded since the order was raised.
  if (props.backlogItem?.purchase_order) {
    purchaseOrder.value = props.backlogItem.purchase_order
    return
  }

  try {
    loading.value = true
    error.value = null
    const results = await api.getPurchaseOrders(props.backlogItem.id)
    purchaseOrder.value = results[0] || null
  } catch (err) {
    error.value = 'Failed to load purchase order'
    console.error('Failed to load purchase order:', err)
  } finally {
    loading.value = false
  }
}

// Re-prime whenever the modal opens, so a second shortage never inherits the
// first one's form values or loaded order.
watch(
  () => [props.isOpen, props.backlogItem, props.mode],
  () => {
    if (!props.isOpen || !props.backlogItem) return

    error.value = null
    purchaseOrder.value = null

    if (isCreateMode.value) {
      resetForm()
    } else {
      loadPurchaseOrder()
    }
  },
  { immediate: true }
)

const submit = async () => {
  if (submitting.value) return

  if (!form.supplier_name) {
    error.value = 'Supplier is required'
    return
  }

  if (!Number.isFinite(Number(form.quantity)) || Number(form.quantity) <= 0) {
    error.value = 'Quantity must be greater than zero'
    return
  }

  if (!form.expected_delivery_date) {
    error.value = 'Expected delivery date is required'
    return
  }

  try {
    submitting.value = true
    error.value = null

    const created = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.supplier_name,
      quantity: Number(form.quantity),
      unit_cost: Number(form.unit_cost) || 0,
      expected_delivery_date: form.expected_delivery_date,
      notes: form.notes || null
    })

    emit('po-created', created)
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to create purchase order'
    console.error('Failed to create purchase order:', err)
  } finally {
    submitting.value = false
  }
}

const close = () => {
  emit('close')
}

const formatDate = (dateString) => {
  if (!dateString) return 'N/A'

  // Build the date from its parts rather than handing the string to Date().
  // A bare 'YYYY-MM-DD' is parsed as UTC midnight and then rendered in local
  // time, which shows the previous day anywhere west of Greenwich.
  const [year, month, day] = dateString.split('-').map(Number)
  if (!year || !month || !day) return 'N/A'

  const date = new Date(year, month - 1, day)
  if (isNaN(date.getTime())) return 'N/A'

  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  })
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 600px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.item-header {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding-bottom: 1.25rem;
  border-bottom: 1px solid #e2e8f0;
  margin-bottom: 1.5rem;
}

.item-title-section {
  flex: 1;
  min-width: 0;
}

.item-name {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0 0 0.375rem 0;
}

.item-meta {
  display: flex;
  gap: 0.75rem;
  font-size: 0.813rem;
  color: #64748b;
  font-family: var(--mono, 'Monaco', 'Courier New', monospace);
}

.shortage-chip {
  flex-shrink: 0;
  padding: 0.375rem 0.75rem;
  border-radius: 6px;
  font-size: 0.813rem;
  font-weight: 600;
  background: var(--alert-wash, #fbeae6);
  color: var(--alert, #a8321e);
  white-space: nowrap;
}

.po-form {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.field-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.field-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.field-input {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.938rem;
  font-family: inherit;
  color: #0f172a;
  background: white;
  width: 100%;
}

.field-input:focus {
  outline: none;
  border-color: var(--accent, #1d4e6f);
  box-shadow: 0 0 0 3px var(--accent-wash, #eaf0f4);
}

textarea.field-input {
  resize: vertical;
}

.total-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 1rem;
  border-top: 1px solid #e2e8f0;
}

.total-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.total-value {
  font-size: 1.375rem;
  font-weight: 700;
  color: #0f172a;
}

.form-error {
  padding: 0.75rem 1rem;
  border-radius: 8px;
  background: var(--alert-wash, #fbeae6);
  color: var(--alert, #a8321e);
  font-size: 0.875rem;
  font-weight: 500;
}

.state-message {
  padding: 2rem 0;
  text-align: center;
  color: #64748b;
  font-size: 0.938rem;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1.5rem;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.info-item.full-width {
  grid-column: 1 / -1;
}

.info-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
}

.info-value.mono {
  font-family: var(--mono, 'Monaco', 'Courier New', monospace);
  color: var(--accent, #1d4e6f);
}

.status-chip {
  display: inline-block;
  padding: 0.25rem 0.625rem;
  border-radius: 6px;
  font-size: 0.813rem;
  font-weight: 600;
  background: var(--warn-wash, #fbf1de);
  color: var(--warn, #9a6410);
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary {
  padding: 0.625rem 1.25rem;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  color: #334155;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  padding: 0.625rem 1.25rem;
  background: var(--accent, #1d4e6f);
  border: 1px solid var(--accent, #1d4e6f);
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  color: white;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-primary:hover:not(:disabled) {
  filter: brightness(1.15);
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
