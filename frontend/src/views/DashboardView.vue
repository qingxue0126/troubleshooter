<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { checkHealth, fetchDemoScenarios, fetchInvestigations } from '@/api/client'

const healthy = ref<boolean | null>(null)
const scenarioCount = ref(0)
const investigationCount = ref(0)
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    healthy.value = await checkHealth()
    const [scenarios, investigations] = await Promise.all([
      fetchDemoScenarios(),
      fetchInvestigations(),
    ])
    scenarioCount.value = scenarios.length
    investigationCount.value = investigations.length
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <h1 class="page-title">概览</h1>
    <p class="page-desc">基于策略与只读 Tool 的告警自动排查演示系统</p>

    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="error" class="error">{{ error }}（请确认后端已启动：uvicorn app.main:app --reload --port 8000）</p>

    <div v-else class="grid grid-3">
      <div class="card">
        <h3>API 状态</h3>
        <p>
          <span :class="['badge', healthy ? 'badge-success' : 'badge-warning']">
            {{ healthy ? '正常' : '异常' }}
          </span>
        </p>
      </div>
      <div class="card">
        <h3>演示场景</h3>
        <p class="muted">{{ scenarioCount }} 个内置场景</p>
        <RouterLink class="btn btn-primary" to="/demo">查看场景</RouterLink>
      </div>
      <div class="card">
        <h3>排查记录</h3>
        <p class="muted">共 {{ investigationCount }} 条</p>
        <RouterLink class="btn btn-secondary" to="/investigations">查看记录</RouterLink>
      </div>
    </div>

    <div class="card" style="margin-top: 16px">
      <h3>快速开始</h3>
      <ol class="muted" style="line-height: 1.8; padding-left: 20px">
        <li>在「演示场景」中选择场景并一键排查</li>
        <li>或在「提交告警」中手动填写告警信息</li>
        <li>在「排查记录」中查看 Timeline 与排查报告</li>
      </ol>
    </div>
  </div>
</template>
