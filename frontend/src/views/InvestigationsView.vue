<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { fetchInvestigations, type InvestigationSummary } from '@/api/client'

const items = ref<InvestigationSummary[]>([])
const loading = ref(true)
const error = ref('')

function statusBadge(status: string) {
  const normalized = status.toLowerCase()
  if (normalized === 'completed') return 'badge-success'
  if (normalized === 'failed' || normalized === 'exhausted') return 'badge-warning'
  return 'badge-info'
}

function formatTime(value: string | null) {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN')
}

onMounted(async () => {
  try {
    items.value = await fetchInvestigations()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <h1 class="page-title">排查记录</h1>
    <p class="page-desc">查看历史排查任务与详情</p>

    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="error" class="error">{{ error }}</p>
    <p v-else-if="items.length === 0" class="muted">暂无记录，请先提交告警或运行演示场景。</p>

    <div v-else class="card">
      <table class="table">
        <thead>
          <tr>
            <th>ID</th>
            <th>服务</th>
            <th>告警类型</th>
            <th>状态</th>
            <th>开始时间</th>
            <th>人工复核</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in items" :key="item.investigation_id">
            <td>{{ item.investigation_id }}</td>
            <td>{{ item.service_name }}</td>
            <td>{{ item.alert_type }}</td>
            <td>
              <span :class="['badge', statusBadge(item.status)]">{{ item.status }}</span>
            </td>
            <td>{{ formatTime(item.started_at) }}</td>
            <td>{{ item.requires_human_review ? '是' : '否' }}</td>
            <td>
              <RouterLink :to="`/investigations/${item.investigation_id}`">详情</RouterLink>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
