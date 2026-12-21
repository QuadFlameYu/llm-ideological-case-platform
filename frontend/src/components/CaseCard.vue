<template>
  <div class="case-card card card-hover" @click="$emit('click')">
    <div class="card-top">
      <el-tag size="small" effect="plain">{{ item.category || '未分类' }}</el-tag>
      <div class="top-right">
        <el-tag v-if="item.review_status && item.review_status !== 'published'" size="small" :type="STATUS_TYPES[item.review_status]">
          {{ STATUS_LABELS[item.review_status] }}
        </el-tag>
        <el-tag v-if="item.source_type" size="small" type="info" effect="plain">{{ SOURCE_TYPE_LABELS[item.source_type] || item.source_type }}</el-tag>
      </div>
    </div>
    <div class="title clamp-2">{{ item.title || '（未命名案例）' }}</div>
    <div class="tags">
      <el-tag v-for="tag in (item.ideological_elements || []).slice(0, 3)" :key="tag" size="small" type="danger" effect="light">{{ tag }}</el-tag>
    </div>
    <div class="meta">
      <span><el-icon><Collection /></el-icon> {{ (item.profession || []).slice(0, 2).join('、') || '专业待定' }}</span>
      <span><el-icon><Calendar /></el-icon> {{ item.publish_date || '待核实' }}</span>
    </div>
    <div class="source">{{ item.source || '来源待补充' }}</div>
  </div>
</template>

<script setup>
import { Collection, Calendar } from '@element-plus/icons-vue'
import { SOURCE_TYPE_LABELS, STATUS_LABELS, STATUS_TYPES } from '@/api/constants'

defineProps({ item: { type: Object, required: true } })
defineEmits(['click'])
</script>

<style scoped>
.case-card {
  cursor: pointer;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 190px;
}
.card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.top-right {
  display: flex;
  gap: 6px;
}
.title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-main);
  line-height: 1.55;
  min-height: 50px;
  transition: color var(--transition);
}
.case-card:hover .title {
  color: var(--primary);
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  min-height: 24px;
}
.meta {
  display: flex;
  justify-content: space-between;
  gap: 6px 10px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: auto;
}
.meta span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.source {
  font-size: 12px;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
