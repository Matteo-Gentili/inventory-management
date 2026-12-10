<template>
  <div class="reports">
    <div class="page-header">
      <h2>{{ t('reports.title') }}</h2>
      <p>{{ t('reports.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else-if="monthlyData.length === 0" class="card empty-state">
      {{ t('reports.noData') }}
    </div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('reports.totalRevenue') }}</div>
          <div class="stat-value">{{ formatCurrency(totalRevenue, currentCurrency) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.avgMonthlyRevenue') }}</div>
          <div class="stat-value">{{ formatCurrency(avgMonthlyRevenue, currentCurrency) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.totalOrders') }}</div>
          <div class="stat-value">{{ totalOrders.toLocaleString() }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('reports.bestQuarter') }}</div>
          <div class="stat-value">{{ bestQuarter ? formatQuarter(bestQuarter) : '-' }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.quarterlyPerformance') }}</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('reports.table.quarter') }}</th>
                <th class="num">{{ t('reports.table.totalOrders') }}</th>
                <th class="num">{{ t('reports.table.totalRevenue') }}</th>
                <th class="num">{{ t('reports.table.avgOrderValue') }}</th>
                <th>{{ t('reports.table.fulfillmentRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="q in quarterlyData" :key="q.quarter">
                <td>
                  <strong>{{ formatQuarter(q.quarter) }}</strong>
                </td>
                <td class="num">{{ q.total_orders.toLocaleString() }}</td>
                <td class="num">{{ formatCurrency(q.total_revenue, currentCurrency) }}</td>
                <td class="num">{{ formatCurrency(q.avg_order_value, currentCurrency) }}</td>
                <td>
                  <span :class="['badge', getFulfillmentClass(q.fulfillment_rate)]">
                    {{ q.fulfillment_rate }}%
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.monthlyRevenueTrend') }}</h3>
        </div>
        <div class="chart-container">
          <div class="bar-chart" role="img" :aria-label="t('reports.monthlyRevenueTrend')">
            <div v-for="month in monthlyData" :key="month.month" class="bar-wrapper">
              <div class="bar-container">
                <div
                  class="bar"
                  :style="{ height: getBarHeight(month.revenue) + 'px' }"
                  :title="
                    formatMonth(month.month) + ': ' + formatCurrency(month.revenue, currentCurrency)
                  "
                ></div>
              </div>
              <div class="bar-label">{{ formatMonth(month.month) }}</div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.monthOverMonth') }}</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('reports.table.month') }}</th>
                <th class="num">{{ t('reports.table.orders') }}</th>
                <th class="num">{{ t('reports.table.revenue') }}</th>
                <th class="num">{{ t('reports.table.change') }}</th>
                <th class="num">{{ t('reports.table.growthRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in monthOverMonth" :key="row.month">
                <td>
                  <strong>{{ formatMonth(row.month) }}</strong>
                </td>
                <td class="num">{{ row.order_count.toLocaleString() }}</td>
                <td class="num">{{ formatCurrency(row.revenue, currentCurrency) }}</td>
                <td class="num">
                  <span v-if="row.change !== null" :class="getChangeClass(row.change)">
                    {{ formatChange(row.change) }}
                  </span>
                  <span v-else>-</span>
                </td>
                <td class="num">
                  <span v-if="row.change !== null" :class="getChangeClass(row.change)">
                    {{ formatGrowthRate(row.growthRate) }}
                  </span>
                  <span v-else>-</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrency } from '../utils/currency'

const BAR_MAX_HEIGHT = 200

export default {
  name: 'Reports',
  setup() {
    const { t, currentLocale, currentCurrency } = useI18n()
    const {
      selectedPeriod,
      selectedLocation,
      selectedCategory,
      selectedStatus,
      getCurrentFilters
    } = useFilters()

    const loading = ref(true)
    const error = ref(null)
    const quarterlyData = ref([])
    const monthlyData = ref([])

    const loadData = async () => {
      try {
        loading.value = true
        error.value = null
        const filters = getCurrentFilters()
        const [quarterly, monthly] = await Promise.all([
          api.getQuarterlyReports(filters),
          api.getMonthlyTrends(filters)
        ])
        quarterlyData.value = quarterly
        monthlyData.value = monthly
      } catch (err) {
        console.error('Failed to load reports:', err)
        error.value = t('reports.loadError', { message: err.message })
      } finally {
        loading.value = false
      }
    }

    watch([selectedPeriod, selectedLocation, selectedCategory, selectedStatus], loadData)
    onMounted(loadData)

    const totalRevenue = computed(() =>
      monthlyData.value.reduce((sum, month) => sum + month.revenue, 0)
    )
    const totalOrders = computed(() =>
      monthlyData.value.reduce((sum, month) => sum + month.order_count, 0)
    )
    const avgMonthlyRevenue = computed(() =>
      monthlyData.value.length > 0 ? totalRevenue.value / monthlyData.value.length : 0
    )
    const bestQuarter = computed(() => {
      const best = quarterlyData.value.reduce(
        (top, q) => (!top || q.total_revenue > top.total_revenue ? q : top),
        null
      )
      return best ? best.quarter : ''
    })

    const maxMonthlyRevenue = computed(() =>
      monthlyData.value.reduce((max, month) => Math.max(max, month.revenue), 0)
    )
    const getBarHeight = (revenue) =>
      maxMonthlyRevenue.value > 0 ? (revenue / maxMonthlyRevenue.value) * BAR_MAX_HEIGHT : 0

    // Each month compared with the previous month in the (filtered) series
    const monthOverMonth = computed(() =>
      monthlyData.value.map((month, i) => {
        const previous = i > 0 ? monthlyData.value[i - 1].revenue : null
        return {
          ...month,
          change: previous === null ? null : month.revenue - previous,
          growthRate: previous ? ((month.revenue - previous) / previous) * 100 : null
        }
      })
    )

    const dateLocale = computed(() => (currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'))

    // 'YYYY-MM' -> 'Jan 2025' / '2025年1月'
    const formatMonth = (monthStr) => {
      const [year, month] = (monthStr || '').split('-').map(Number)
      const date = new Date(year, month - 1, 1)
      if (!year || !month || isNaN(date.getTime())) return monthStr
      return date.toLocaleDateString(dateLocale.value, { year: 'numeric', month: 'short' })
    }

    // 'Q1-2025' -> 'Q1 2025' / '2025年 第1四半期'
    const formatQuarter = (quarterStr) => {
      const match = /^Q(\d)-(\d{4})$/.exec(quarterStr || '')
      return match ? t('reports.quarterLabel', { quarter: match[1], year: match[2] }) : quarterStr
    }

    const formatChange = (change) => {
      if (change === 0) return formatCurrency(0, currentCurrency.value)
      const sign = change > 0 ? '+' : '-'
      return sign + formatCurrency(Math.abs(change), currentCurrency.value)
    }

    const formatGrowthRate = (rate) => {
      if (rate === null) return t('reports.notAvailable')
      return (rate > 0 ? '+' : '') + rate.toFixed(1) + '%'
    }

    const getChangeClass = (change) => {
      if (change > 0) return 'positive-change'
      if (change < 0) return 'negative-change'
      return ''
    }

    const getFulfillmentClass = (rate) => {
      if (rate >= 90) return 'success'
      if (rate >= 75) return 'warning'
      return 'danger'
    }

    return {
      t,
      currentCurrency,
      formatCurrency,
      loading,
      error,
      quarterlyData,
      monthlyData,
      monthOverMonth,
      totalRevenue,
      totalOrders,
      avgMonthlyRevenue,
      bestQuarter,
      getBarHeight,
      formatMonth,
      formatQuarter,
      formatChange,
      formatGrowthRate,
      getChangeClass,
      getFulfillmentClass
    }
  }
}
</script>

<style scoped>
.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.chart-container {
  padding: 1rem 1rem 2rem;
}

.bar-chart {
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  gap: 0.5rem;
  min-height: 250px;
}

.bar-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  max-width: 80px;
}

.bar-container {
  height: 200px;
  display: flex;
  align-items: flex-end;
  width: 100%;
}

.bar {
  width: 100%;
  background: #3b82f6;
  border-radius: 4px 4px 0 0;
  transition:
    height 0.3s ease,
    background 0.15s ease;
}

.bar:hover {
  background: #2563eb;
}

.bar-label {
  margin-top: 1.5rem;
  font-size: 0.75rem;
  color: #64748b;
  text-align: center;
  transform: rotate(-45deg);
  white-space: nowrap;
}

.positive-change {
  color: #059669;
  font-weight: 600;
}

.negative-change {
  color: #dc2626;
  font-weight: 600;
}
</style>
