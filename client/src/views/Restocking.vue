<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budget') }}</h3>
          <span class="budget-value">{{ formatCurrency(budget, currentCurrency) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          class="budget-slider"
          type="range"
          min="0"
          :max="maxBudget"
          :step="BUDGET_STEP"
          :aria-label="t('restocking.budget')"
          :aria-valuetext="formatCurrency(budget, currentCurrency)"
        />
        <div class="budget-scale">
          <span>{{ formatCurrency(0, currentCurrency) }}</span>
          <span>{{ t('restocking.fullRestock') }}: {{ formatCurrency(fullRestockCost, currentCurrency) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.orderTotal') }}</div>
          <div class="stat-value">{{ formatCurrency(orderTotal, currentCurrency) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remainingBudget') }}</div>
          <div class="stat-value">{{ formatCurrency(remainingBudget, currentCurrency) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ recommendations.length }} / {{ forecasts.length }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.longestLeadTime') }}</div>
          <div class="stat-value">{{ t('restocking.days', { count: longestLeadTime }) }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
          <button
            class="place-order-button"
            :disabled="recommendations.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="submittedOrder" class="notice success" role="status">
          {{ t('restocking.orderPlaced', { number: submittedOrder.order_number }) }}
          <router-link to="/orders">{{ t('restocking.viewInOrders') }}</router-link>
        </div>
        <div v-if="submitError" class="notice danger" role="alert">{{ submitError }}</div>

        <p class="method-note">{{ t('restocking.methodNote') }}</p>

        <div v-if="recommendations.length === 0" class="empty-state">
          {{ t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="line in recommendations" :key="line.item_sku">
                <td>
                  <strong>{{ translateProductName(line.item_name) }}</strong>
                  <div class="sku">{{ line.item_sku }}</div>
                </td>
                <td><span :class="['badge', line.trend]">{{ t(`trends.${line.trend}`) }}</span></td>
                <td class="num">
                  {{ line.quantity.toLocaleString() }}
                  <span v-if="line.partial" class="partial">
                    {{ t('restocking.partial', { target: line.target.toLocaleString() }) }}
                  </span>
                </td>
                <td class="num">{{ formatCurrencyWithDecimals(line.unit_cost, currentCurrency, 2) }}</td>
                <td class="num">{{ formatCurrency(line.line_total, currentCurrency) }}</td>
                <td class="num">{{ t('restocking.days', { count: line.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 500
const TREND_PRIORITY = { increasing: 0, stable: 1, decreasing: 2 }

// Work in integer cents so the budget check matches the server exactly.
const toCents = (amount) => Math.round(amount * 100)

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(0)
    const submitting = ref(false)
    const submittedOrder = ref(null)
    const submitError = ref(null)

    const fullRestockCost = computed(() =>
      forecasts.value.reduce((sum, f) => sum + toCents(f.unit_cost) * f.forecasted_demand, 0) / 100
    )

    const maxBudget = computed(() => Math.ceil(fullRestockCost.value / 1000) * 1000)

    // Rising demand first, then the largest forecast increase.
    const prioritizedForecasts = computed(() =>
      [...forecasts.value].sort((a, b) =>
        (TREND_PRIORITY[a.trend] ?? 3) - (TREND_PRIORITY[b.trend] ?? 3) ||
        (b.forecasted_demand - b.current_demand) - (a.forecasted_demand - a.current_demand)
      )
    )

    // Fill the budget in priority order; a line that no longer fits in full gets the units that do.
    const recommendations = computed(() => {
      let remaining = toCents(budget.value)
      const lines = []
      for (const f of prioritizedForecasts.value) {
        const unitCents = toCents(f.unit_cost)
        const target = f.forecasted_demand
        if (unitCents <= 0 || target <= 0) continue
        const quantity = Math.min(target, Math.floor(remaining / unitCents))
        if (quantity <= 0) continue
        const lineCents = quantity * unitCents
        remaining -= lineCents
        lines.push({
          item_sku: f.item_sku,
          item_name: f.item_name,
          trend: f.trend,
          target,
          quantity,
          partial: quantity < target,
          unit_cost: f.unit_cost,
          line_total: lineCents / 100,
          lead_time_days: f.lead_time_days
        })
      }
      return lines
    })

    const orderTotal = computed(() =>
      recommendations.value.reduce((sum, line) => sum + toCents(line.line_total), 0) / 100
    )
    const remainingBudget = computed(() => (toCents(budget.value) - toCents(orderTotal.value)) / 100)
    const longestLeadTime = computed(() =>
      recommendations.value.reduce((max, line) => Math.max(max, line.lead_time_days), 0)
    )

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
        budget.value = Math.round(maxBudget.value / 2 / BUDGET_STEP) * BUDGET_STEP
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      if (recommendations.value.length === 0 || submitting.value) return
      submitting.value = true
      submitError.value = null
      submittedOrder.value = null
      try {
        submittedOrder.value = await api.createRestockingOrder({
          budget: budget.value,
          items: recommendations.value.map(line => ({ item_sku: line.item_sku, quantity: line.quantity }))
        })
      } catch (err) {
        const detail = err.response?.data?.detail
        submitError.value = t('restocking.orderFailed') + ' ' + (typeof detail === 'string' ? detail : err.message)
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      currentCurrency,
      translateProductName,
      formatCurrency,
      formatCurrencyWithDecimals,
      BUDGET_STEP,
      loading,
      error,
      forecasts,
      budget,
      maxBudget,
      fullRestockCost,
      recommendations,
      orderTotal,
      remainingBudget,
      longestLeadTime,
      submitting,
      submittedOrder,
      submitError,
      placeOrder
    }
  }
}
</script>

<style scoped>
/* Four stat cards: allow them on one row where the global 280px minimum would wrap the last one */
.stats-grid {
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
  font-variant-numeric: tabular-nums;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
  margin: 0.5rem 0;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  color: #64748b;
  font-size: 0.813rem;
}

.place-order-button {
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 8px;
  padding: 0.625rem 1.25rem;
  font-weight: 600;
  font-size: 0.875rem;
  cursor: pointer;
  transition: background 0.15s ease;
}

.place-order-button:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-button:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.notice {
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
  font-size: 0.875rem;
}

.notice.success {
  background: #d1fae5;
  color: #065f46;
}

.notice.success a {
  color: #065f46;
  font-weight: 600;
  margin-left: 0.5rem;
}

.notice.danger {
  background: #fecaca;
  color: #991b1b;
}

.method-note {
  color: #64748b;
  font-size: 0.813rem;
  margin-bottom: 0.75rem;
}

.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.sku {
  color: #64748b;
  font-size: 0.75rem;
}

.partial {
  display: block;
  color: #92400e;
  font-size: 0.75rem;
}
</style>
