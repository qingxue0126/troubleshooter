<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand">Troubleshooter</div>
      <div class="brand-sub">智能告警排查助手 · Demo</div>
      <nav>
        <RouterLink class="nav-link" to="/">概览</RouterLink>
        <RouterLink class="nav-link" to="/demo">演示场景</RouterLink>
        <RouterLink class="nav-link" to="/submit">提交告警</RouterLink>
        <RouterLink class="nav-link" to="/investigations">排查记录</RouterLink>
      </nav>
    </aside>
    <main class="content">
      <RouterView />
    </main>
  </div>
</template>
