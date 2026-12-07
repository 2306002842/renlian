# 简易人脸识别系统

> 基于 Django 5 + MySQL 8 + face_recognition（dlib）的 B/S 架构课程项目。摄像头抓拍 → 128 维特征提取 → 1:N 比对 → 六种结果判定 → 全链路写库，前端提供人员底库、识别记录、统计看板三个视角。

---

## 一、技术栈

| 层 | 选型 | 版本 | 备注 |
|---|---|---|---|
| 语言 | Python | 3.12.5 | — |
| Web 框架 | Django | 5.2 | 使用内置 `@login_required` 做鉴权 |
| 数据库 | MySQL | 8.0 | utf8mb4 字符集 |
| 驱动 | mysqlclient | ≥2.1 | Django 默认的 MySQL 后端 |
| 人脸检测 / 特征 | face_recognition + dlib-bin | 1.3.0 / 19.24.6 | 预编译 wheel，Windows 免编译 |
| 图像处理 | Pillow + OpenCV | 13 / 5.1 | EXIF 校正 + 缩略图 |
| 数值计算 | NumPy | 2.5 | 向量距离计算 |
| 前端 UI | Bootstrap | 5.3 | 本地打包到 `static/vendor/` |
| 图表 | ECharts | 5.5 | 本地打包，离线可用 |
| 表格导出 | openpyxl | 3.1 | 最近 1000 条记录导出 Excel |

## 二、目录结构

```
renlian/
├── manage.py                  # Django 入口
├── start.ps1                  # 一键启动（设置密码 + runserver）
├── requirements.txt
│
├── simpleface/                # Django 项目配置
│   ├── settings.py            # 数据库 / 阈值 / MEDIA_ROOT
│   ├── urls.py                # 总路由
│   ├── wsgi.py / asgi.py
│   └── __init__.py
│
├── faceapp/                   # 唯一业务应用
│   ├── migrations/
│   ├── models.py              # Person / FaceFeature / RecognizeLog
│   ├── admin.py               # 三个模型的后台注册
│   ├── urls.py                # 全部页面路由 + API
│   │
│   ├── views/
│   │   ├── pages.py           # 5 个 HTML 页面的渲染函数
│   │   ├── person.py          # 人员 CRUD（列表/保存/删除）
│   │   ├── face.py            # 人脸录入 / 删除 / 识别核心接口
│   │   ├── record.py          # 识别记录分页 + Excel 导出
│   │   └── stats.py           # 统计看板三块数据
│   │
│   ├── utils/
│   │   ├── face.py            # detect → encode → match 全部集中在这里
│   │   └── response.py        # ok() / fail() 统一响应
│   │
│   ├── templates/
│   │   ├── base.html          # 导航栏 + toast 容器 + Bootstrap 引入
│   │   ├── login.html
│   │   ├── recognize.html     # 摄像头 + 识别结果面板
│   │   ├── persons.html       # 人员表格 + 新增/编辑模态框
│   │   ├── records.html       # 记录表格 + 结果筛选 + 搜索
│   │   └── dashboard.html     # 4 卡片 + 饼图 + 柱图
│   │
│   └── static/
│       ├── css/app.css
│       ├── js/common.js       # getCookie / postJSON / postForm / toast
│       ├── js/camera.js       # 摄像头开关 / 抓拍 / 渲染结果
│       ├── js/persons.js      # 人员表格 + CRUD
│       ├── js/face.js         # 录入人脸 / 删除人脸
│       ├── js/records.js      # 记录表格 + 筛选
│       ├── js/dashboard.js    # fetch + ECharts 初始化
│       └── vendor/            # bootstrap.min.css / bootstrap.bundle.min.js / echarts.min.js
│
├── scripts/                   # 命令行工具，方便本地验证
│   ├── init_data.py           # 建账号 + 10 名演示人员
│   ├── load_face.py           # 把一张照片录入某人员底库
│   ├── check_face.py          # 单图自检 / 两图比对距离
│   └── verify_match.py        # 命令行 1:N 识别
│
├── photos/                    # 演示照片
│   ├── P001.jpg / P001_2.jpg  # 同一人的两张（用于验证 success）
│   ├── P002.jpg               # 另一人的（用于验证 success）
│   ├── stranger.jpg           # 陌生人（用于验证 unmatched）
│   ├── two_people.jpg         # 两人同框（用于验证 multi_face）
│   ├── landscape.jpg          # 无脸风景（用于验证 no_face）
│   └── far_small.jpg          # 人脸过小人像（用于验证 too_small）
│
└── media/                     # Django MEDIA_ROOT，运行时自动创建
    ├── faces/                 # 底库原始照片
    └── captures/YYYYMMDD/    # 每次识别的抓拍图
```

---

## 三、系统架构

```
┌─────────────────────────── 浏览器（Chrome / Edge）───────────────────────────┐
│                                                                                │
│  /login/ ──认证──▶ /recognize/ ──抓拍┐                                         │
│                     /persons/       │  fetch('/api/...')                       │
│                     /records/       │  postForm('/api/...', FormData)          │
│                     /dashboard/     │  postJSON('/api/...', JSON)              │
│                                     ▼                                          │
└────────────────────────────────────────────────────────────────────────────────┘
                                      │ HTTPS / HTTP
                                      ▼
┌────────────────────────── Django 5.2（runserver）─────────────────────────────┐
│                                                                                │
│  中间件：Session → CSRF → LoginRequired                                        │
│                                                                                │
│  /api/persons/*    → views/person.py    → Person.objects.xxx()                 │
│  /api/face/*       → views/face.py      → utils/face.py 调 face_recognition   │
│  /api/recognize/   → views/face.py      → 校验 → 比对 → 写 RecognizeLog        │
│  /api/records/*    → views/record.py    → 分页 / openpyxl 导出                 │
│  /api/stats/       → views/stats.py     → Count + TruncDate 分组               │
│                                                                                │
└───────────────────────────────────────┬────────────────────────────────────────┘
                                        │ mysqlclient
                                        ▼
┌────────────────────────────── MySQL 8.0（simple_face 库）──────────────────────┐
│                                                                                │
│  person           face_feature         recognize_log                           │
│  ────────         ────────────         ─────────────                           │
│  id               id                   id                                      │
│  code(唯一)       person_id(FK)        person_id(FK, 可空)                     │
│  name             image                image                                    │
│  department       embedding(JSON 128)  distance                                │
│  status           created_at           result(六种枚举)                        │
│  remark                                operator_id(FK, 可空)                    │
│  created_at                            created_at                              │
│                                                                                │
└────────────────────────────────────────────────────────────────────────────────┘
```

## 四、数据库设计

### 4.1 person —— 人员档案

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BigAutoField | 主键 |
| code | CharField(20) UNIQUE | 人员编号（如 P001），录入人脸时用编号关联 |
| name | CharField(30) | 姓名 |
| department | CharField(50) | 部门 |
| status | CharField(10) | `active`=在册 / `disabled`=停用，比对时只取 active |
| remark | CharField(200) | 备注，可空 |
| created_at | DateTimeField | 自动写入 |

### 4.2 face_feature —— 人脸特征

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BigAutoField | 主键 |
| person | ForeignKey(Person) | 外键，级联删除 |
| image | ImageField | 原始照片，存 `media/faces/` |
| embedding | JSONField | 128 维浮点数数组，直接序列化 dlib 输出 |
| created_at | DateTimeField | 自动写入 |

> **设计说明**：虽然一个人可以有多张，但当前实现是"重新录入时覆盖旧特征"（`FaceFeature.objects.filter(person=person).delete()`），保证一人一份最新底库，便于后续扩展成"平均特征"时改造。

### 4.3 recognize_log —— 识别记录

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BigAutoField | 主键 |
| person | ForeignKey(Person, null=True) | 匹配到的人员，感知失败（无脸/多人/过小）时为 NULL |
| image | ImageField | 本次抓拍图，存 `media/captures/YYYYMMDD/` |
| distance | FloatField(null=True) | face_distance 的原始距离，感知失败时为 NULL |
| result | CharField(20) | 六种枚举，见下一节 |
| operator | ForeignKey(User, null=True) | 操作账号（哪个登录用户发起的识别） |
| created_at | DateTimeField | 自动写入 |

---

## 五、六种识别结果与阈值

全部阈值集中在 `simpleface/settings.py`，用环境变量可覆盖：

```python
FACE_MATCH_THRESHOLD = 0.40   # ≤ 这个距离才算"成功"
FACE_LOW_THRESHOLD   = 0.50   # (0.40, 0.50] 认为"相似度偏低"
FACE_MIN_SIZE        = 80     # 人脸短边（px）小于这个值判定"过小"
```

### 5.1 判定逻辑

```
                 face_distance（欧氏距离，0 = 完全相同，1 = 无关）
                 │
    感知层        │                          决策层
    ───  ─────────┼─────────────────────────────────────────
                 │
    无脸/多人/过小  │   → 直接返回 result ∈ {no_face, multi_face, too_small}
                 │
    有脸、尺寸合规 │   → 与底库做 1:N 比对，得到最小距离 best_dist
                 │
                 ├── best_dist ≤ 0.40  → success + 返回人员信息
                 ├── 0.40 < d ≤ 0.50   → low     + 返回人员信息（提示重试）
                 └── best_dist > 0.50   → unmatched + person=NULL（不暴露候选）
```

### 5.2 结果常量

在 `faceapp/models.py` 中定义，views 和前端都引用同一组常量，防止字符串散落：

| result 值 | 中文 | 触发 | 是否写 RecognizeLog |
|---|---|---|---|
| `success` | 识别成功 | 距离 ≤ 0.40 | ✅ |
| `low` | 相似度偏低 | 0.40 < 距离 ≤ 0.50 | ✅ |
| `unmatched` | 未查询到 | 距离 > 0.50 或底库为空 | ✅ person=NULL |
| `no_face` | 未检测到人脸 | `face_locations` 返回空 | ✅ distance=NULL |
| `multi_face` | 检测到多张人脸 | `len(locations) > 1` | ✅ distance=NULL |
| `too_small` | 人脸过小 | `min(宽, 高) < 80` | ✅ distance=NULL |

---

## 六、识别流水线详解

核心代码集中在 `faceapp/utils/face.py`，流程如下：

```
POST /api/recognize/  (multipart/form-data, 字段名 image)
         │
         ▼
  ┌─ 校验上传 ─────────────────────────────────────────────┐
  │  1) file 非空                                            │
  │  2) size ≤ 5MB（FACE_MAX_UPLOAD_MB 可配）                │
  │  3) 后缀 ∈ {jpg, jpeg, png}                              │
  └─────────────────────────────────────────────────────────┘
         │
         ▼
  ┌─ analyze(file_obj) 检测 + 质量校验 ────────────────────┐
  │                                                          │
  │  image = PIL.open → EXIF 校正 → RGB → thumbnail(800)     │
  │  rgb = np.array(image)                                   │
  │                                                          │
  │  locations = face_recognition.face_locations(            │
  │        rgb, model="hog")    # HOG 检测器，CPU 友好       │
  │                                                          │
  │  if not locations   → return {result: "no_face"}         │
  │  if len > 1        → return {result: "multi_face"}       │
  │  size = min(right-left, bottom-top)                      │
  │  if size < 80      → return {result: "too_small"}        │
  │                                                          │
  │  encoding = face_recognition.face_encodings(             │
  │        rgb, known_face_locations=[locations[0]],          │
  │        num_jitters=1)    # 采样 1 次，取速度              │
  │                                                          │
  │  return {                                                │
  │      result: "ok",                                       │
  │      embedding: [128 个 float],                          │
  │      box: [left, top, right, bottom],                    │
  │      size: size                                          │
  │  }                                                       │
  └──────────────────────────────────────────────────────────┘
         │ result="ok"
         ▼
  ┌─ match(embedding) 1:N 比对 ────────────────────────────┐
  │                                                          │
  │  features = FaceFeature.objects                          │
  │      .filter(person__status="active")                    │
  │      .select_related("person")                           │
  │                                                          │
  │  if empty → return {result:"unmatched", person: None}   │
  │                                                          │
  │  matrix = np.array([f.embedding for f in features])      │
  │  distances = face_recognition.face_distance(             │
  │        matrix, np.array(embedding))                      │
  │                                                          │
  │  best = argmin(distances)                                │
  │  distance = distances[best]                             │
  │  person = features[best].person                          │
  │                                                          │
  │  if distance ≤ 0.40 → result="success"                   │
  │  elif distance ≤ 0.50 → result="low"                      │
  │  else                → result="unmatched", person=None   │
  │                                                          │
  │  return {result, person, distance}                       │
  └──────────────────────────────────────────────────────────┘
         │
         ▼
  ┌─ 写 RecognizeLog ──────────────────────────────────────┐
  │  1) 创建 RecognizeLog 实例                                │
  │  2) 把抓拍图 .save("capture.jpg", ContentFile(raw))       │
  │  3) save()                                               │
  │  4) 返回 JSON：result / message / person / distance /    │
  │     similarity / log_id / capture_url                    │
  └──────────────────────────────────────────────────────────┘
```

### 6.1 关键设计选择

1. **感知失败也写日志** —— 即使画面无脸也会生成一条 `RecognizeLog` 且保存抓拍图，便于回溯"谁拿着一张没脸的照片刷门禁"。
2. **低相似度不暴露身份** —— 当 `best_dist > 0.50` 时 `person = None`，只返回"未查询到"，避免泄露底库人员名单。
3. **底库只取 active** —— `Person.STATUS_DISABLED` 的人不会被匹配到，但历史识别记录仍保留。
4. **重新录入覆盖而非追加** —— `FaceFeature.objects.filter(person).delete()` 后再插入，避免同一人多条特征漂移导致最小距离被稀释。
5. **num_jitters=1** —— dlib 默认采样 100 次取平均，课程项目 CPU 上太慢，固定 1 次在 400ms 左右完成检测 + 编码。

---

## 七、接口详细文档

所有接口返回统一 JSON：

```json
{
  "status": true,                 // true = 业务成功
  "data": { ... },                // 业务数据
  "error": null                   // 失败时这里是前端可直接展示的中文
}
```

所有 POST 接口除 `/api/persons/save/` 外均要求表单；`/api/persons/save/` 要求 `Content-Type: application/json`。所有请求必须带 CSRF Token（`X-CSRFToken` 头）。

### 7.1 人员相关

#### `GET /api/persons/?page=&keyword=`

分页，每页 8 条。keyword 按姓名或编号做 `icontains` 搜索。

响应：
```json
{
  "status": true,
  "data": {
    "list": [ { "id": 1, "code": "P001", "name": "张三", "department": "市场部",
                "status": "active", "status_text": "在册", "remark": "",
                "face_count": 1 } ],
    "page": 1, "pages": 2, "total": 10
  }
}
```

#### `POST /api/persons/save/`（新增 / 修改，JSON body）

```json
{ "id": null, "code": "P011", "name": "测试人员",
  "department": "测试部", "status": "active", "remark": "" }
```

- `id` 为 null 时新增，有值时修改该人员
- 编号唯一校验；缺少 code / name / department 任何一个返回失败

#### `POST /api/persons/<int:person_id>/delete/`

级联删除 `FaceFeature` 和 `RecognizeLog`（但日志 `SET_NULL` 保留）。

### 7.2 人脸相关

#### `POST /api/face/register/`（multipart）

| 字段 | 类型 | 说明 |
|---|---|---|
| person_id | str | 人员主键 |
| image | File | 照片，最大 5MB，JPG/PNG |

响应：
```json
{ "status": true,
  "data": { "result": "ok", "message": "张三 的人脸录入成功", "face_id": 5 } }
```

感知失败直接返回 `{ "result": "no_face", "message": "未检测到人脸，请正对摄像头" }` 等。

#### `POST /api/face/<int:person_id>/delete/`

删除该人员所有 FaceFeature。

#### `POST /api/recognize/`（multipart）

与 `/api/face/register/` 不同，识别不要求 person_id，它自己去底库比对。

响应分两类：

**识别成功 / 相似度偏低 / 未查询到**（已进入比对）：
```json
{ "status": true,
  "data": { "result": "success",
            "message": "识别成功",
            "person": { "id":1, "code":"P001", "name":"张三", "department":"市场部" },
            "distance": 0.3577,
            "similarity": 64.2,
            "log_id": 51,
            "capture_url": "/media/captures/20261207/capture.jpg" } }
```

**感知失败**（无脸 / 多人 / 过小，根本没进入比对）：
```json
{ "status": true,
  "data": { "result": "no_face",
            "message": "未检测到人脸，请正对摄像头",
            "person": null, "distance": null, "similarity": null,
            "log_id": 52, "capture_url": "/media/captures/20261207/capture.jpg" } }
```

### 7.3 识别记录

#### `GET /api/records/?page=&result=&keyword=`

分页，每页 10 条。result 过滤六种枚举值；keyword 按姓名或编号搜索。

#### `GET /api/records/export/`

导出最近 1000 条记录为 `recognize_logs.xlsx`，表头：序号 / 识别时间 / 结果 / 姓名 / 编号 / 距离 / 操作账号。

### 7.4 统计看板

#### `GET /api/stats/`

一次返回三块数据：

```json
{
  "status": true,
  "data": {
    "today": {
      "total": 5, "success": 1, "failed": 4, "rate": 20.0
    },
    "distribution": [
      { "result": "success", "label": "识别成功", "count": 1 },
      { "result": "low",     "label": "相似度偏低", "count": 0 },
      { "result": "unmatched","label": "未查询到",   "count": 1 },
      { "result": "no_face", "label": "未检测到人脸", "count": 1 },
      { "result": "multi_face","label": "检测到多张人脸","count": 1 },
      { "result": "too_small","label": "人脸过小",   "count": 1 }
    ],
    "week": {
      "labels": ["12-01","12-02","12-03","12-04","12-05","12-06","12-07"],
      "counts": [0, 0, 0, 0, 0, 0, 5]
    }
  }
}
```

> **注意**：distribution 六类总是全部返回，没有的类型 count=0，保证 ECharts 图例稳定。

---

## 八、前端页面一览

| 页面 | 路由 | 核心逻辑 |
|---|---|---|
| 登录 | `/login/` | Django `LoginView`，失败后回到 `/login/?next=...` |
| 人脸识别 | `/recognize/` | `getUserMedia` 抓帧 → canvas 截图 → `POST /api/recognize/` → 弹窗显示结果 + 抓拍图 |
| 人员管理 | `/persons/` | `GET /api/persons/?page=N` 渲染表格，模态框表单走 `POST /api/persons/save/`，文件上传走 `POST /api/face/register/` |
| 识别记录 | `/records/` | `GET /api/records/?result=&keyword=&page=N` + `<a href="/api/records/export/">` 一键导出 |
| 统计看板 | `/dashboard/` | `GET /api/stats/` → 填四张卡片 + ECharts 环形饼图 + ECharts 柱状图 |

### 8.1 前端架构要点

1. **本地 vendor** —— Bootstrap 与 ECharts 都下载到 `static/vendor/`，不依赖外网 CDN。
2. **统一工具函数**（`common.js`）
   - `postJSON(url, obj)` — 序列化 body，自动带 `X-CSRFToken`
   - `postForm(url, FormData)` — 文件上传场景
   - `toast(message, type)` — 右上角 3 秒自动消失的 toast
   - `escapeHtml(text)` — 所有动态拼字符串都先过，防 XSS
3. **摄像头控制**（`camera.js`）
   - `getUserMedia` 拿到 video stream，`canvas.toBlob` 截图为 JPEG
   - 识别时禁用按钮防止重复点击
   - 关闭摄像头时 `track.stop()` 不残留
4. **ECharts 布局**（`dashboard.js`）
   - 环形饼图 `radius: ['40%', '65%']`
   - 柱状图 `minInterval: 1` 强制 Y 轴整数
   - `window.resize` 时调用 `.resize()` 自适应

---

## 九、本地运行步骤

### 9.1 环境准备

- Python 3.12（dlib-bin 这个 wheel 只覆盖 cp312-win_amd64）
- MySQL 8.0 已启动
- pip 镜像（国内网络强烈建议）：
  ```powershell
  pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
  ```

### 9.2 安装依赖

```powershell
pip install -r requirements.txt
```

> `dlib-bin==19.24.6` 是预编译 wheel，**不需要 C++ Build Tools**，这是 Windows 下跑 dlib 的关键点。如果安装的是源码版 `dlib`，则会触发 CMake + Visual Studio 编译，耗时长且容易失败。

### 9.3 创建数据库

```sql
CREATE DATABASE IF NOT EXISTS simple_face
    DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 9.4 启动

```powershell
# 方式 A：手动
$env:DB_PASSWORD = "你的 MySQL root 密码"
python manage.py migrate
python scripts/init_data.py
python scripts/load_face.py P001 photos/P001.jpg
python scripts/load_face.py P002 photos/P002.jpg
python manage.py runserver 127.0.0.1:8000

# 方式 B：一键
.\start.ps1
```

### 9.5 访问

- **服务地址**：http://127.0.0.1:8000
- **演示账号**：`demo / demo123456`
- **管理员**：`admin / admin123456`（可进 `/admin/` 后台管理）

> 摄像头识别必须用 `http://localhost` 或 `http://127.0.0.1` 访问，浏览器对非安全域会拒绝 `getUserMedia`。

### 9.6 命令行验证

```powershell
# 单图自检：检测人脸数 + 位置 + 尺寸
python scripts/check_face.py photos/P001.jpg

# 两图比对同一人距离（0.35 左右就是同一人）
python scripts/check_face.py photos/P001.jpg photos/P001_2.jpg

# 命令行 1:N 识别一张照片
python scripts/verify_match.py photos/P001_2.jpg   # → success, P001 张三

# 录入新人员的人脸
python scripts/load_face.py P003 photos/P003.jpg
```

---

## 十、已验证的 25 项测试清单

使用 Django `Client` 在启动阶段跑通：

| # | 项 | 预期 |
|---|---|---|
| 1 | 未登录访问 `/recognize/` | 302 跳 `/login/?next=...` |
| 2 | demo 账号登录 | 成功 |
| 3–6 | 四个页面 `/recognize` `/persons` `/records` `/dashboard` | 全部 200 |
| 7 | `GET /api/persons/` | 10 条 + 分页信息 |
| 8 | `POST /api/recognize` stranger.jpg | unmatched, distance > 0.5 |
| 9–10 | 录入 P002 人脸 | 返回 ok + FaceFeature 落库 |
| 11 | `POST /api/recognize` P001_2.jpg | success + person=P001 |
| 12 | 两人同框 two_people.jpg | multi_face |
| 13 | 无脸 landscape.jpg | no_face |
| 14 | 过小人脸 far_small.jpg | too_small |
| 15 | `GET /api/records/` | 总数 ≥ 5 |
| 16 | 记录覆盖六种结果 | 集合相等 |
| 17 | 抓拍图 URL 可访问 | 200 |
| 18 | `GET /api/stats/` | today.total ≥ 5 |
| 19 | 结果分布含六类 | 长度 = 6 |
| 20 | `/api/records/export/` | 返回 xlsx 文件 > 2KB |
| 21 | 新增人员 P011 | 落库 |
| 22 | 修改姓名 | 生效 |
| 23 | 删除人员 | 从列表消失 |
| 24 | 删除人脸特征 | FaceFeature 清空 |
| 25 | Django `manage.py check` | 无错误 |

浏览器端：登录跳转、识别页按钮、人员表格已录入标签、看板 ECharts 饼图和柱图均渲染，控制台零错误。

---

## 十一、阈值与距离的经验

| 阈值 | 效果 |
|---|---|
| 0.35 | 非常严格，误拒多（课程演示不推荐） |
| **0.40** | **本项目采用**，公开资料上一般以 0.6 为分界，但 dlib 训练数据不同，实测在自己底库上 0.40 效果最好 |
| 0.50 | 偏宽松，误接受变多，但本项目在 >0.40 时提示"相似度偏低"让用户重试 |
| > 0.50 | 直接判定未查询到 |

如果识别误接受太多，调小 `FACE_MATCH_THRESHOLD`；如果误拒太多（明明是本人却识别失败），调大或提升上传图片质量。

---

## 十二、常见问题

| 症状 | 可能原因 | 解决 |
|---|---|---|
| `ModuleNotFoundError: face_recognition` | 没装 dlib-bin | `pip install dlib-bin==19.24.6` 然后 `face_recognition==1.3.0`（这个 wheel 只覆盖 cp312） |
| MySQL `Access denied` | root 密码不对 | 查 settings.py 里的 DB_PASSWORD，或设置环境变量 |
| `SSL certificate ... unable to get local issuer certificate` | 公司代理 SSL 中间人 | 仓库本地 `git config --local http.sslBackend schannel`，让 git 用 Windows 证书库 |
| `PermissionError: [WinError 5] 拒绝访问` 打开摄像头 | 被其他程序占用 | 关闭微信视频/QQ/IDE 等占用摄像头的程序 |
| `notAllowedError` 打开摄像头 | 浏览器权限没给 | 地址栏左侧锁图标 → 摄像头 → 允许 |
| 前端 toast 弹不出 | CSRF Token 丢失 | 确认请求带了 `X-CSRFToken` 头，cookie 里有 `csrftoken` |
| 看板数字全 0 | 今天还没做识别 | 先跑一次摄像头识别，或用 `scripts/verify_match.py` 制造记录 |
