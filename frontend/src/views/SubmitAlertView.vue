<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { submitInvestigation } from '@/api/client'

const router = useRouter()
const submitting = ref(false)
const error = ref('')

const form = ref({
  service_name: 'gateway-service',
  alert_type: 'interface_timeout',
  severity: 'WARNING',
  environment: 'production',
  endpoint: '',
  trace_id: '',
  error_message: '',
  scenario_id: '',
})

const alertTypes = [
  'interface_timeout',
  'error_rate_high',
  'rt_spike',
  'qps_spike',
  'qps_drop',
  'cpu_high',
  'memory_high',
  'oom',
  'gc_abnormal',
  'downstream_timeout',
  'db_pool_exhausted',
  'mq_backlog',
]

async function onSubmit() {
  submitting.value = true
  error.value = ''
  try {
    const detail = await submitInvestigation({
      service_name: form.value.service_name,
      alert_type: form.value.alert_type,
      severity: form.value.severity,
      environment: form.value.environment,
      endpoint: form.value.endpoint || null,
      trace_id: form.value.trace_id || null,
      error_message: form.value.error_message,
      scenario_id: form.value.scenario_id || null,
    })
    router.push(`/investigations/${detail.investigation_id}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '提交失败'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div>
    <h1 class="page-title">提交告警</h1>
    <p class="page-desc">手动填写告警信息，触发策略匹配与 Tool 并行采集</p>

    <form class="card form-grid" style="max-width: 640px" @submit.prevent="onSubmit">
      <label>
        服务名
        <input v-model="form.service_name" required placeholder="gateway-service" />
      </label>
      <label>
        告警类型
        <select v-model="form.alert_type">
          <option v-for="t in alertTypes" :key="t" :value="t">{{ t }}</option>
        </select>
      </label>
      <label>
        严重级别
        <select v-model="form.severity">
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>
      </label>
      <label>
        环境
        <input v-model="form.environment" placeholder="production" />
      </label>
      <label>
        Endpoint（可选）
        <input v-model="form.endpoint" placeholder="/api/v1/orders" />
      </label>
      <label>
        Trace ID（可选）
        <input v-model="form.trace_id" placeholder="trace-abc123" />
      </label>
      <label>
        场景 ID（可选，用于加载 Mock 数据）
        <input v-model="form.scenario_id" placeholder="gateway_timeout" />
      </label>
      <label>
        错误信息
        <textarea v-model="form.error_message" required placeholder="描述告警现象…" />
      </label>

      <p v-if="error" class="error">{{ error }}</p>

      <button class="btn btn-primary" type="submit" :disabled="submitting">
        {{ submitting ? '排查中…' : '开始排查' }}
      </button>
    </form>
  </div>
</template>
