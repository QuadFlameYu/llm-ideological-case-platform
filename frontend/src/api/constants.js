export const CATEGORIES = ['人物案例', '政策文件', '行业案例', '新闻资讯', '专业资料', '项目资料']

export const CATEGORY_DESC = {
  人物案例: '以具体人物或群体为核心，介绍事迹与贡献',
  政策文件: '政策、法规、规划、意见、通知等规范性文件',
  行业案例: '反映行业现状、经验与趋势的典型实践',
  新闻资讯: '新闻事件、最新动态、活动报道等时事信息',
  专业资料: '专业知识、学术研究、技术原理与教学资料',
  项目资料: '以具体项目为核心，介绍背景、过程与成果',
}

export const STATUS_LABELS = {
  draft: '草稿',
  pending: '待审核',
  needs_supplement: '需补充',
  rejected: '审核驳回',
  published: '已发布',
  offline: '已下线',
}

export const STATUS_TYPES = {
  draft: 'info',
  pending: 'warning',
  needs_supplement: 'warning',
  rejected: 'danger',
  published: 'success',
  offline: 'info',
}

export const STATUS_OPTIONS = [
  { value: 'draft', label: '草稿' },
  { value: 'pending', label: '待审核' },
  { value: 'needs_supplement', label: '需补充' },
  { value: 'rejected', label: '审核驳回' },
  { value: 'published', label: '已发布' },
  { value: 'offline', label: '已下线' },
]

export const SOURCE_TYPE_LABELS = {
  crawler: '网络采集',
  manual: '人工导入',
  teacher: '教师上传',
  ai: 'AI生成',
}

export const ROLE_LABELS = {
  student: '学生',
  teacher: '教师',
  admin: '管理员',
}

export const ROLE_TYPES = {
  student: 'info',
  teacher: 'success',
  admin: 'danger',
}

export const ACCOUNT_STATUS_LABELS = {
  active: '正常',
  frozen: '已冻结',
}

export const REVIEW_RESULT_LABELS = {
  approved: '通过',
  needs_supplement: '需补充',
  rejected: '驳回',
  offline: '下线',
}

export const AUDIT_ACTIONS = {
  role_change: '改角色',
  freeze: '冻结',
  unfreeze: '解冻',
  reset_password: '重置密码',
  login_failed: '登录失败',
  logout: '退出登录',
  password_change: '修改密码',
  user_create: '创建账号',
  case_review: '案例审核',
  case_publish: '管理员直接发布',
  case_offline: '案例下线',
  case_delete: '删除案例',
  export: '案例导出',
  import: '语料导入',
  tag_create: '新增思政标签',
  tag_update: '编辑/停用思政标签',
  profession_create: '新增专业',
  profession_update: '编辑/停用专业',
  kb_sync_failed: '知识库同步失败',
}

export const SORT_OPTIONS = [
  { value: 'publish_date,desc', label: '最新发布' },
  { value: 'hot,desc', label: '最热' },
  { value: 'collect_date,desc', label: '最近采集' },
]

export const PASSWORD_HINT = '长度不少于 8 位，须同时包含字母和数字'

export const FIELD_LABELS = {
  title: '案例标题',
  category: '内容分类',
  source: '来源',
  source_url: '原文链接',
  background: '案例背景',
  process: '案例过程',
  result: '案例成果',
  teaching_value: '教学应用价值',
  keywords: '关键词',
  professional_knowledge: '专业知识点',
  profession: '适用专业',
  ideological_elements: '思政标签',
  content: '原文文件',
}
