# FantasyCube 1.0.3 — 完整交接文档

## 基本信息

| 项目 | 值 |
|------|-----|
| 版本 | 1.0.3 |
| 分支 | `codex/1.0.3-public-hardening` |
| 最新 commit | `23dcc2c` |
| GitHub | https://github.com/ImyoungF/FantasyCube |
| 线上 | https://fantasycube.top |
| 源码包 | `FantasyCube-1.0.3-macbook.zip` (1.6 MB) |
| Git Bundle | `FantasyCube-1.0.3-full.bundle` |
| ZIP SHA-256 | `6fb9c4cf7da7973d880b909ce680846193b5944e4293ffa6a98b2bc11a0c9e8e` |

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | React 19 + Vite + TailwindCSS + Zustand |
| 后端 | Flask + Waitress (Python 3.12+) |
| PDF | pypdf, PyMuPDF, pdfplumber, pypdfium2, reportlab |
| OCR | Tesseract (pytesseract) |
| 压缩 | Ghostscript + pypdf 无损 |
| 测试 | pytest + ruff + bandit + ESLint |
| 打包 | package_review.py (确定性构建) |

## 项目结构

```
FantasyCube/
├── app/                          # Flask 后端
│   ├── server.py                 # 入口
│   ├── utils.py                  # PDF 处理函数库
│   ├── compression_engine.py     # 智能压缩引擎
│   ├── job_store.py              # SQLite 任务持久化
│   ├── job_worker.py             # Worker 子进程
│   ├── job_operations.py         # 任务执行 (OCR/修复/压缩/PDFA)
│   ├── blueprints/
│   │   ├── system.py             # 健康/留言/静态/法律页面
│   │   ├── general.py            # 合并/拆分/旋转/裁剪
│   │   ├── security.py           # 水印/加密/涂抹/隐私
│   │   ├── convert.py            # 格式转换
│   │   ├── misc.py               # 页码/压缩/提取/去空白
│   │   └── jobs.py               # 统一任务 API
│   └── static/                   # 前端构建产物
├── pdf-toolbox-pro/              # React 前端
│   ├── src/
│   │   ├── components/           # UI 组件
│   │   ├── data/tools.js         # 工具定义
│   │   ├── stores/               # Zustand 状态
│   │   └── hooks/                # 自定义 Hooks
│   └── public/                   # 静态资源 + 法律页面
├── tests/                        # pytest 测试 (51 passed)
├── scripts/                      # 构建/验证/冒烟测试
├── deploy/                       # 部署脚本
├── CODEX-APPLY-AND-VERIFY.md     # Codex 验收手册
└── package_review.py             # 确定性打包工具
```

## MacBook 安装步骤

### 1. 解压源码

```bash
# 方式一: zip 解压（无 git 历史）
unzip FantasyCube-1.0.3-macbook.zip -d FantasyCube
cd FantasyCube

# 方式二: git bundle（含完整历史）
git clone FantasyCube-1.0.3-full.bundle FantasyCube
cd FantasyCube
git checkout codex/1.0.3-public-hardening
```

### 2. 安装系统依赖

```bash
# 必装
brew install python@3.12 node@22

# 可选（按需）
brew install tesseract tesseract-lang    # OCR
brew install ghostscript qpdf            # 压缩/修复
brew install --cask libreoffice          # Office 互转
```

### 3. Python 环境

```bash
python3.12 -m venv .venv-1.0.3
source .venv-1.0.3/bin/activate
pip install --upgrade pip
pip install -r app/requirements.lock.txt
pip install -r app/requirements-dev.txt
```

### 4. 前端构建

```bash
cd pdf-toolbox-pro
npm ci --ignore-scripts
npm run build
cd ..
rm -rf app/static/assets
cp -R pdf-toolbox-pro/dist/* app/static/
```

### 5. 启动

```bash
cd app && python server.py
# → http://127.0.0.1:8082
```

### 6. 运行测试

```bash
pytest -v                    # 预期 51 passed, 0 failed, 3 skipped
ruff check app tests scripts # 预期 All checks passed
python scripts/smoke_test.py # 预期 health 1.0.3, merged 2 pages
```

## 环境变量

```
FANTASYCUBE_API_TOKEN=xxx            # 线上必设 (>=24 字符)
FANTASYCUBE_ADMIN_TOKEN=xxx          # 管理员凭证 (>=24 字符, 不得复用 API Token)
FANTASYCUBE_SESSION_SECRET=xxx       # 会话加密密钥 (>=32 字符)
FANTASYCUBE_REQUIRE_AUTH=1           # 强制认证
FANTASYCUBE_PUBLIC_MODE=1            # 公网模式
FANTASYCUBE_SESSION_COOKIE_SECURE=1  # HTTPS only cookie
FANTASYCUBE_HOST=127.0.0.1           # 本地可跳过认证
FANTASYCUBE_TRUST_PROXY=1            # 反代后启用
```

## 1.0.3 核心变更

- **会话隔离**: 签名 HttpOnly 匿名浏览器会话，任务归属绑定
- **管理员分离**: ADMIN_TOKEN 独立于 API_TOKEN，用户无法删留言
- **配额限制**: 每会话存储上限 1024MB，最多 10 个待处理任务
- **法律合规**: /privacy, /terms, /robots.txt, /sitemap.xml
- **SEO 元数据**: canonical, Open Graph, Twitter Card
- **公网加固**: HTTPS-only, secure cookies, Nginx 限流, 不可变缓存
- **文案修正**: "本地处理" → "会话隔离"

## 验证结果 (2026-06-21)

```
Python compile：PASS
pytest：51 passed, 0 failed, 3 skipped
Ruff：PASS
Bandit Medium/High：0
ESLint：PASS
Vite build：PASS (1802 modules, 345 kB / gzip 105 kB)
npm audit：0 vulnerabilities
Smoke test：PASS (health 1.0.3, merged 2 pages)
匿名会话隔离：PASS (B 看不到 A 的任务)
管理员权限分离：PASS (用户→403, 管理员→200)
确定性打包：PASS (两次 SHA-256 一致)
Windows BAT：PASS (启停正常)
Docker build：FAIL (USTC 镜像不可达，网络问题)
```

## 功能对照（缺工具时）

| 缺失工具 | 受影响功能 |
|----------|-----------|
| Tesseract | OCR 识别、可搜索 PDF |
| Ghostscript | 智能压缩（回退 pypdf 无损） |
| QPDF | PDF 修复 |
| LibreOffice | Office ↔ PDF 互转 |

## 已知问题

`system.py:delete_message` 中 `request.remote_addr` 检查未覆盖 IPv6-mapped IPv4 (`::ffff:127.0.0.1`)，无 ADMIN_TOKEN 时 localhost 可绕过 403。

## 快速命令备忘

```bash
# 前端开发
cd pdf-toolbox-pro && npm run dev

# 同步前端产物
rm -rf app/static/assets && cp -R pdf-toolbox-pro/dist/* app/static/

# 重新打包
SOURCE_DATE_EPOCH=1700000000 python package_review.py --output ../FantasyCube.zip

# Gunicorn 生产启动
gunicorn -w 4 -b 0.0.0.0:8082 server:app
```
