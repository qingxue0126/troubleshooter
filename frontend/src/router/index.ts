import { createRouter, createWebHistory } from 'vue-router'
import DashboardView from '@/views/DashboardView.vue'
import InvestigationsView from '@/views/InvestigationsView.vue'
import InvestigationDetailView from '@/views/InvestigationDetailView.vue'
import SubmitAlertView from '@/views/SubmitAlertView.vue'
import DemoScenariosView from '@/views/DemoScenariosView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'dashboard', component: DashboardView },
    { path: '/investigations', name: 'investigations', component: InvestigationsView },
    { path: '/investigations/:id', name: 'investigation-detail', component: InvestigationDetailView },
    { path: '/submit', name: 'submit', component: SubmitAlertView },
    { path: '/demo', name: 'demo', component: DemoScenariosView },
  ],
})

export default router
