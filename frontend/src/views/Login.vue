<template>
  <div class="login-page">
    <div class="login-box">
      <div class="brand">
        <div class="brand-logo">
          <el-icon :size="40"><Reading /></el-icon>
        </div>
        <h1>基于大语言模型的<br />课程思政案例库平台</h1>
        <p>智能生成 · 精准检索 · 共建共享</p>
        <div class="brand-tags">
          <el-tag effect="dark" type="primary" round>AI 辅助生成</el-tag>
          <el-tag effect="dark" type="success" round>多维度检索</el-tag>
          <el-tag effect="dark" type="warning" round>审核发布</el-tag>
        </div>
      </div>
      <div class="form-area">
        <div class="login-card">
          <div class="form-title">账号登录</div>
          <el-form ref="formRef" :model="form" :rules="rules" size="large" @keyup.enter="handleLogin">
            <el-form-item prop="username">
              <el-input v-model="form.username" placeholder="请输入用户名" :prefix-icon="User" />
            </el-form-item>
            <el-form-item prop="password">
              <el-input v-model="form.password" type="password" placeholder="请输入密码" show-password :prefix-icon="Lock" />
            </el-form-item>
            <el-button type="primary" size="large" class="submit" :loading="loading" @click="handleLogin">登 录</el-button>
          </el-form>
          <div class="hint">账号由管理员创建，平台不开放自助注册</div>
          <el-divider>演示账号</el-divider>
          <div class="test-accounts">
            <span class="acc" @click="fill('student01')">学生 student01</span>
            <span class="acc" @click="fill('teacher01')">教师 teacher01</span>
            <span class="acc" @click="fill('admin01')">管理员 admin01</span>
          </div>
          <div class="pwd-hint">密码均为 Demo1234</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const formRef = ref(null)
const loading = ref(false)
const form = reactive({ username: '', password: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  await formRef.value.validate()
  loading.value = true
  try {
    const user = await userStore.login(form)
    ElMessage.success('登录成功')
    if (user.must_change_password) {
      router.push('/profile?force=1')
      return
    }
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    router.push(redirect)
  } catch {
  } finally {
    loading.value = false
  }
}

function fill(username) {
  form.username = username
  form.password = 'Demo1234'
  ElMessage.info('已填入演示账号')
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(circle at 18% 18%, rgba(201, 162, 39, 0.2), transparent 42%),
    linear-gradient(135deg, #4f0a12 0%, #6b0f1a 55%, #8a1c24 100%);
  position: relative;
  overflow: hidden;
  padding: 20px;
}
.login-box {
  display: flex;
  background: rgba(255, 253, 248, 0.97);
  border-radius: 16px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
  overflow: hidden;
  width: 860px;
  max-width: 100%;
  min-height: 520px;
}
.brand {
  width: 46%;
  background: linear-gradient(150deg, #7a1420, #a61b29);
  color: #fff;
  padding: 48px 36px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 18px;
}
.brand-logo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 16px;
}
.brand h1 {
  font-size: 26px;
  line-height: 1.5;
  margin: 0;
  font-weight: 700;
}
.brand p {
  font-size: 15px;
  color: rgba(255, 255, 255, 0.85);
  margin: 0;
}
.brand-tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.form-area {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px;
}
.login-card {
  width: 100%;
  max-width: 360px;
}
.form-title {
  font-size: 22px;
  font-weight: 700;
  font-family: var(--font-serif);
  color: var(--text-main);
  margin-bottom: 24px;
}
.submit {
  width: 100%;
  letter-spacing: 4px;
  transition: background-color var(--transition), border-color var(--transition), transform var(--transition);
}
.submit:active {
  transform: translateY(1px);
}
.hint {
  margin-top: 14px;
  font-size: 12px;
  color: var(--text-secondary);
  text-align: center;
}
.test-accounts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}
.acc {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: #f7f2e7;
  border: 1px solid var(--border-color);
  color: var(--text-regular);
  cursor: pointer;
  transition: all 0.2s;
}
.acc:hover {
  color: var(--primary);
  border-color: var(--primary);
}
.pwd-hint {
  margin-top: 10px;
  text-align: center;
  font-size: 12px;
  color: var(--text-secondary);
}
@media (max-width: 760px) {
  .login-box {
    flex-direction: column;
    min-height: 0;
  }
  .brand {
    width: 100%;
    padding: 28px 24px;
    gap: 12px;
  }
  .brand-logo {
    width: 52px;
    height: 52px;
    border-radius: 12px;
  }
  .brand h1 {
    font-size: 20px;
  }
  .brand p {
    font-size: 14px;
  }
  .brand-tags {
    display: none;
  }
  .form-area {
    padding: 24px 20px 28px;
  }
  .form-title {
    font-size: 20px;
    margin-bottom: 18px;
  }
}
</style>
