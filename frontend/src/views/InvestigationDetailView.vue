<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { fetchInvestigation, type InvestigationDetail } from '@/api/client'

const route = useRoute()
const detail = ref<InvestigationDetail | null>(null)
const loading = ref(true)
const error = ref('')

const reportText = computed(() => {
  if (!detail.value) return ''
  if (detail.value.rendered_report) return detail.value.rendered_report
  if (detail.value.report) return JSON.stringify(detail.value.report, null, 2)
  return '暂无报告'
})

function formatTime(value: string | null) {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN')
}

function eventLabel(type: string) {
  const map: Record<string, string> = {
    alert_received: '收到告警',
    env_normalized: '环境标准化',
    strategy_loaded: '策略加载',
    tool_executed: 'Tool 执行',
    evidence_collected: '证据汇总',
    report_generated: '报告生成',
    investigation_completed: '排查完成',
  }
  return map[type] || type
}

onMounted(async () => {
  const id = route.params.id as string
  try {
    detail.value = await fetchInvestigation(id)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <h1 class="page-title">排查详情</h1>
    <p v-if="detail" class="page-desc">{{ detail.investigation_id }}</p>

    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="error" class="error">{{ error }}</p>

    <template v-else-if="detail">
      <div class="grid grid-2" style="margin-bottom: 16px">
        <div class="card">
          <h3>基本信息</h3>
          <p><strong>状态：</strong>{{ detail.status }}</p>
          <p><strong>策略：</strong>{{ detail.strategy_id || '-' }}</p>
          <p><strong>环境：</strong>{{ detail.normalized_environment || '-' }}</p>
          <p><strong>人工复核：</strong>{{ detail.requires_human_review ? '需要' : '不需要' }}</p>
          <p><strong>开始：</strong>{{ formatTime(detail.started_at) }}</p>
          <p><strong>结束：</strong>{{ formatTime(detail.finished_at) }}</p>
        </div>
        <div class="card">
          <h3>告警信息</h3>
          <pre style="font-size: 13px; overflow: auto">{{ JSON.stringify(detail.alert, null, 2) }}</pre>
        </div>
      </div>

      <div class="card" style="margin-bottom: 16px">
        <h3>Timeline</h3>
        <div class="timeline">
          <div v-for="(event, idx) in detail.timeline" :key="idx" class="timeline-item">
            <div style="font-size: 12px; color: var(--muted)">
              {{ formatTime(event.timestamp) }} · {{ eventLabel(event.event_type) }}
            </div>
            <div>{{ event.summary }}</div>
          </div>
        </div>
      </div>

      <div class="card" style="margin-bottom: 16px">
        <h3>Tool 结果（{{ detail.tool_results.length }}）</h3>
        <pre style="font-size: 12px; overflow: auto; max-height: 320px">{{
          JSON.stringify(detail.tool_results, null, 2)
        }}</pre>
      </div>

      <div class="card">
        <h3>排查报告</h3>
        <div class="report-markdown">{{ reportText }}</div>
      </div>
    </template>
  </div>
</template>
