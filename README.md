# 简易人脸识别系统

基于 Django 5 + MySQL + face_recognition（dlib）的 B/S 架构课程项目，支持摄像头抓拍识别、人员底库管理、识别记录追踪与统计看板。

## 技术栈

- 后端：Python 3.12、Django 5.2、MySQL 8.0、mysqlclient
- 算法：face_recognition 1.3.0、dlib-bin 19.24.6、OpenCV、NumPy
- 前端：Bootstrap 5.3、ECharts 5.5、原生 JS
- 存储：本地文件系统（人脸照片、抓拍图）

## 目录结构

```
renlian/
├── manage.py
├── simpleface/           # Django 项目配置
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── faceapp/              # 主业务应用
│   ├── models.py         # Person / FaceFeature / RecognizeLog
│   ├── urls.py
│   ├── views/
│   │   ├── face.py       # 人脸录入、识别接口
│   │   ├── person.py     # 人员 CRUD
│   │   ├── record.py     # 记录查询与导出
│   │   ├── stats.py      # 统计看板数据
│   │   └── pages.py      # 页面路由
│   ├── utils/
│   │   ├── face.py       # detect / encode / 1:N match
│   │   └── response.py   # ok/fail 统一响应
│   ├── templates/
│   │   ├── base.html
│   │   ├── login.html
│   │   ├── recognize.html
│   │   ├── persons.html
│   │   ├── records.html
│   │   └── dashboard.html
│   └── static/
│       ├── css/app.css
│       ├── js/*.js
│       └── vendor/       # 本地打包的 Bootstrap + ECharts
├── scripts/              # 命令行脚本
├── photos/               # 演示照片
├── media/                # Django MEDIA_ROOT（运行时生成）
└── requirements.txt
```

## 数据库

MySQL 8.0，库名 `simple_face`，三张表：

| 表 | 作用 |
|---|---|
| person | 人员档案（编号、姓名、部门、状态） |
| face_feature | 人脸特征（128 维向量，JSON 存储） |
| recognize_log | 每次识别的完整记录（含抓拍图、距离、结果） |

## 六种识别结果

| result 值 | 中文 | 触发条件 |
|---|---|---|
| `success` | 识别成功 | 距离 ≤ 0.40 |
| `low` | 相似度偏低 | 0.40 < 距离 ≤ 0.50 |
| `unmatched` | 未查询到 | 距离 > 0.50 或底库为空 |
| `no_face` | 未检测到人脸 | 画面无脸 |
| `multi_face` | 检测到多张人脸 | 画面多人 |
| `too_small` | 人脸过小 | 人脸短边 < 80 px |

阈值集中在 `settings.py`：`FACE_MATCH_THRESHOLD`、`FACE_LOW_THRESHOLD`、`FACE_MIN_SIZE`，可通过环境变量覆盖。

## 启动

```powershell
$env:DB_PASSWORD = "你的 MySQL root 密码"
python manage.py migrate
python scripts/init_data.py          # 创建 admin / demo 账号 + 10 名演示人员
python scripts/load_face.py P001 photos/P001.jpg
python scripts/load_face.py P002 photos/P002.jpg
python manage.py runserver 127.0.0.1:8000
```

或直接：

```powershell
.\start.ps1
```

### 演示账号

- admin / admin123456（管理员）
- demo / demo123456（演示）

## 接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/persons/?page=&keyword=` | 人员列表 |
| POST | `/api/persons/save/` | 新增 / 修改人员（JSON） |
| POST | `/api/persons/<id>/delete/` | 删除人员 |
| POST | `/api/face/register/` | 录入人脸（multipart） |
| POST | `/api/face/<id>/delete/` | 删除人员的人脸 |
| POST | `/api/recognize/` | 摄像头 / 图片识别（multipart） |
| GET | `/api/records/?page=&result=&keyword=` | 识别记录 |
| GET | `/api/records/export/` | 导出 Excel（最近 1000 条） |
| GET | `/api/stats/` | 统计看板数据 |

## 命令行工具

- `scripts/check_face.py 图片A [图片B]` — 单图自检 / 两图比对距离
- `scripts/load_face.py 编号 图片` — 命令行录入人脸
- `scripts/verify_match.py 图片` — 命令行 1:N 识别
- `scripts/init_data.py` — 初始化账号与演示人员

## 识别流水线

```
图片 → PIL EXIF 校正 → 最长边缩到 800px
     → face_recognition.face_locations(model=hog)
     → 校验：无脸 / 多人 / 尺寸过小
     → face_encodings(num_jitters=1) 提取 128 维向量
     → 与底库特征矩阵做 face_distance（欧氏距离）
     → 最小距离与 0.40 / 0.50 阈值比较，判定结果
     → 写 RecognizeLog，成功时不低相似度候选身份
```

## 统计看板

`GET /api/stats/` 一次返回三块数据：

1. **今日四项汇总** — 总次数 / 成功 / 失败 / 成功率
2. **六种结果分布** — 用 `GROUP BY result` 得到计数，没有的类型补 0
3. **近 7 天柱状图** — `TruncDate(created_at)` 截断日期后分组计数，再补齐空天

前端用 ECharts 渲染环形饼图和柱状图，窗口 resize 自动重绘。
