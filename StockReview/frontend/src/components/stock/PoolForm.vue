<template>
  <el-form :model="form" label-width="80px" :rules="rules" ref="formRef">
    <el-form-item label="股票代码" prop="stock_code">
      <el-input v-model="form.stock_code" placeholder="如 600519" maxlength="6" @input="onCodeInput" />
    </el-form-item>
    <el-form-item label="股票名称" prop="stock_name">
      <el-input v-model="form.stock_name" placeholder="如 贵州茅台" maxlength="20" />
    </el-form-item>
    <el-form-item label="入选日期" prop="add_date">
      <el-date-picker v-model="form.add_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
    </el-form-item>
    <el-form-item label="入选价格" prop="add_price">
      <el-input-number v-model="form.add_price" :min="0.01" :precision="2" style="width: 100%" />
    </el-form-item>
    <el-form-item label="预测方向" prop="predict_direction">
      <el-radio-group v-model="form.predict_direction">
        <el-radio value="up">看涨</el-radio>
        <el-radio value="down">看跌</el-radio>
        <el-radio value="shock">震荡</el-radio>
      </el-radio-group>
    </el-form-item>
    <el-form-item label="目标价">
      <el-input-number v-model="form.target_price" :min="0.01" :precision="2" style="width: 100%" />
    </el-form-item>
    <el-form-item label="止损价">
      <el-input-number v-model="form.stop_price" :min="0.01" :precision="2" style="width: 100%" />
    </el-form-item>
    <el-form-item label="信心等级">
      <el-rate v-model="form.confidence" :max="5" />
    </el-form-item>
    <el-form-item label="标签">
      <el-input v-model="form.tags" placeholder="逗号分隔，如 芯片,新能源" />
    </el-form-item>
    <el-form-item label="入选理由">
      <el-input v-model="form.reason" type="textarea" :rows="3" />
    </el-form-item>
    <el-form-item>
      <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      <el-button @click="$emit('cancel')">取消</el-button>
    </el-form-item>
  </el-form>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

const props = defineProps({
  data: Object,
})
const emit = defineEmits(['submit', 'cancel'])

const formRef = ref(null)
const submitting = ref(false)

const form = reactive({
  stock_code: '',
  stock_name: '',
  add_date: '',
  add_price: 0,
  predict_direction: 'up',
  target_price: null,
  stop_price: null,
  confidence: 3,
  tags: '',
  reason: '',
})

const rules = {
  stock_code: [
    { required: true, message: '请输入股票代码', trigger: 'blur' },
    { pattern: /^\d{6}$/, message: '必须是6位数字代码', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        if (value && /^\d{6}$/.test(value) && !(value.startsWith('60') || value.startsWith('00'))) {
          callback(new Error('仅支持沪深主板（60/00 开头）'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
  stock_name: [{ required: true, message: '请输入股票名称', trigger: 'blur' }],
  add_date: [{ required: true, message: '请选择入选日期', trigger: 'change' }],
  add_price: [{ required: true, message: '请输入入选价格', trigger: 'blur' }],
  predict_direction: [{ required: true, message: '请选择预测方向', trigger: 'change' }],
}

watch(() => props.data, (val) => {
  if (val) {
    Object.assign(form, {
      stock_code: val.stock_code || '',
      stock_name: val.stock_name || '',
      add_date: val.add_date || '',
      add_price: val.add_price ?? 0,
      predict_direction: val.predict_direction || 'up',
      target_price: val.target_price ?? null,
      stop_price: val.stop_price ?? null,
      confidence: val.confidence ?? 3,
      tags: val.tags || '',
      reason: val.reason || '',
      pool_type: val.pool_type || '',
    })
  }
}, { immediate: true })

function onCodeInput() {
  form.stock_code = form.stock_code.replace(/\D/g, '').slice(0, 6)
}

async function handleSubmit() {
  try {
    await formRef.value.validate()
  } catch {
    ElMessage.warning('请检查表单填写是否完整')
    return
  }
  submitting.value = true
  try {
    emit('submit', { ...form })
  } finally {
    submitting.value = false
  }
}
</script>
