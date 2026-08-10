<template>
  <div class="tag-filter">
    <el-tag
      v-for="tag in tags"
      :key="tag"
      :type="modelValue === tag ? '' : 'info'"
      :effect="modelValue === tag ? 'dark' : 'plain'"
      @click="$emit('update:modelValue', modelValue === tag ? '' : tag)"
      class="filter-tag"
    >
      {{ tag }}
    </el-tag>
  </div>
</template>

<script setup>
defineProps({
  tags: { type: Array, default: () => [] },
  modelValue: { type: String, default: '' },
})
defineEmits(['update:modelValue'])
</script>

<style scoped>
.tag-filter {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.filter-tag {
  cursor: pointer;
  transition: all 0.2s;
}
</style>
