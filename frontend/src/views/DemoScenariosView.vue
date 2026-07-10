<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { fetchDemoScenarios, submitInvestigation, type DemoScenario } from '@/api/client'

const router = useRouter()
const scenarios = ref<DemoScenario[]>([])
const loading = ref(true)
const runningId = ref<string | null>(null)
const error = ref('')

onMounted(async () => {
  try {
    scenarios.value = await fetchDemoScenarios()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载场景失败'
  } finally {
    loading.value = false
  }
})

async function runScenario(scenario: DemoScenario) {
  runningId.value = scenario.scenario_id
  error.value = ''
  try {
    const detail = await submitInvestigation({
      service_name: scenario.service_name,
      alert_type: scenario.alert_type,
      severity: 'CRITICAL',
      environment: 'production',
      error_message: `[演示] ${scenario.title}`,
      scenario_id: scenario.scenario_id,
    })
    router.push(`/investigations/${detail.investigation_id}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '排查失败'
  } finally {
    runningId.value = null
  }
}
</script>

<template>
  <div>
    <h1 class="page-title">演示场景</h1>
    <p class="page-desc">选择内置场景，自动加载 Mock 数据并执行排查</p>

    <p v-if="loading" class="muted">加载中…</p>
    <p v-if="error" class="error">{{ error }}</p>

    <div v-if="!loading" class="grid grid-2">
      <div v-for="item in scenarios" :key="item.scenario_id" class="card">
        <h3>{{ item.title }}</h3>
        <p class="muted">{{ item.description }}</p>
        <p style="font-size: 13px; margin: 12px 0">
          <span class="badge badge-info">{{ item.service_name }}</span>
          <span class="badge badge-info" style="margin-left: 6px">{{ item.alert_type }}</span>
        </p>
        <button
          class="btn btn-primary"
          :disabled="runningId === item.scenario_id"
          @click="runScenario(item)"
        >
          {{ runningId === item.scenario_id ? '排查中…' : '一键排查' }}
        </button>
      </div>
    </div>
  </div>
</template>
