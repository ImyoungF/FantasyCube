# FantasyCube 1.0.0 项目打包说明

打包日期：2026-07-03  
项目名称：FantasyCube  
当前版本：1.0.0  
项目定位：万能工具箱方向，当前核心能力是在线 PDF 处理工作台  
线上域名：https://fantasycube.top/  
服务器 IP：47.108.231.127  
备案号：滇ICP备2026013458号  
Cloudflare NS：brianna.ns.cloudflare.com、jihoon.ns.cloudflare.com

## 当前首页信息

首页主标题：

```text
百用成器，
游刃有余
```

标题字体已调整为中文优先字体栈：

```css
"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif
```

线上静态资源已验证：

- JS：`index-BM0DTTRF.js`
- CSS：`index-mx0YkhF5.css`

## 项目简介

FantasyCube 是 React 19 前端 + Flask 后端的在线 PDF 工具箱。前端负责工具选择、上传、可视化操作、任务中心和批量工作流；后端负责 PDF 合并、拆分、压缩、OCR、转换、安全处理和异步任务队列。

公开站点通过 HTTPS 上传文件到服务器临时处理，后台任务按匿名会话隔离，结果自动过期清理。项目也可以本机自托管运行。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | React 19、Vite 8、TailwindCSS 4、Zustand |
| 后端 | Python、Flask、Waitress |
| PDF 处理 | pypdf、PyMuPDF、pdfplumber、pypdfium2、reportlab |
| OCR | Tesseract、pytesseract、OCRmyPDF 可选 |
| 压缩 | Ghostscript 可选、内置无损优化 |
| 任务系统 | SQLite、隔离 Worker 子进程 |
| 测试 | pytest、前端 ESLint、API smoke test |

## 主要目录

```text
FantasyCube/
├── app/                      Flask 后端与静态资源目录
│   ├── server.py             后端入口
│   ├── utils.py              PDF 工具函数
│   ├── compression_engine.py 智能压缩引擎
│   ├── job_store.py          SQLite 任务持久化
│   ├── job_worker.py         Worker 子进程管理
│   ├── job_operations.py     异步任务执行逻辑
│   ├── blueprints/           API 蓝图
│   └── static/               前端构建产物
├── pdf-toolbox-pro/          React + Vite 前端源码
│   ├── src/components/       UI 与工具页面组件
│   ├── src/data/tools.js     工具定义
│   ├── src/hooks/            前端 hooks
│   ├── src/stores/           Zustand 状态
│   └── dist/                 最新前端构建产物
├── tests/                    pytest 测试
├── deploy/                   部署相关脚本
├── scripts/                  辅助脚本
├── README.md                 项目主说明
├── AGENTS.md                 AI Agent 操作规范
└── PROJECT_PACKAGE_INFO.md   本打包说明
```

## 核心功能

- 页面编辑：合并 PDF、拆分、旋转、裁剪、删除页面、提取页面、页面工作台
- 水印标记：添加水印、添加页码
- 安全保护：加密、解密、涂抹修订、隐私清理
- 格式转换：PDF 转图片、Word、Excel、文本，图片转 PDF，Office 转 PDF，PDF/A 归档
- 压缩修复：智能压缩、PDF 修复、去空白页
- 提取分析：OCR 文字识别、提取图片、PDF 属性查看
- 效率工具：批量工作流、任务中心、后台任务取消/重试/下载

## 本地启动

后端：

```bash
cd app
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

访问：

```text
http://127.0.0.1:8082
```

前端开发：

```bash
cd pdf-toolbox-pro
npm install
npm run dev
```

Vite 开发环境代理 `/api` 到 `127.0.0.1:8082`。

## 构建与同步

前端构建：

```bash
cd pdf-toolbox-pro
npm run build
```

同步到 Flask 静态目录：

```bash
rm -rf app/static/assets
cp -R pdf-toolbox-pro/dist/* app/static/
```

## 服务器部署信息

当前线上服务：

- 域名：`fantasycube.top`
- HTTPS：Let's Encrypt 证书
- Nginx 静态目录：`/opt/fantasycube/static`
- 后端工作目录：`/opt/fantasycube`
- systemd 服务：`fantasycube.service`
- 后端入口：`/opt/fantasycube/server.py`
- 后端监听：`127.0.0.1:8082`
- Nginx 代理：`/api/` → `127.0.0.1:8082`

静态资源部署方式：

```bash
rm -rf /opt/fantasycube/static/assets
cp -R static/* /opt/fantasycube/static/
```

后端部署后重启：

```bash
systemctl restart fantasycube.service
```

Nginx 配置检查和重载通常需要 root 权限：

```bash
nginx -t
systemctl reload nginx
```

## 环境变量

公开部署建议配置：

```bash
FANTASYCUBE_PUBLIC_MODE=1
FANTASYCUBE_API_TOKEN=至少 24 个字符
FANTASYCUBE_SESSION_SECRET=至少 32 个字符
FANTASYCUBE_SECURE_COOKIES=1
```

不要把真实 token、secret、证书私钥、服务器登录凭据写入源码或压缩包。

## 测试记录

最近一次完整本地检查结果：

```text
python -m pytest -q              54 passed
npm run lint                     passed
npm run build                    passed
python tests/test_core_fixes.py  passed
python test_apis.py              passed
```

本次打包前已重新执行：

```text
npm run build                    passed
```

## API 概览

健康检查：

```text
GET /api/v1/health
```

任务系统：

```text
POST   /api/v1/jobs/{operation}
GET    /api/v1/jobs
GET    /api/v1/jobs/{id}
POST   /api/v1/jobs/{id}/cancel
POST   /api/v1/jobs/{id}/retry
GET    /api/v1/jobs/{id}/download
DELETE /api/v1/jobs/{id}
GET    /api/v1/jobs/capabilities
```

常用同步接口：

```text
POST /api/v1/general/merge-pdfs
POST /api/v1/general/split-pages
POST /api/v1/security/add-watermark
POST /api/v1/security/add-password
POST /api/v1/misc/compress-pdf
POST /api/v1/convert/pdf-to-images
```

## 打包内容说明

本压缩包包含当前源码、后端、前端源码、最新前端构建产物、Flask 静态目录、测试、部署脚本和文档。

本压缩包刻意排除：

- `node_modules/`
- `.venv/`
- `__pycache__/`
- `.pytest_cache/`
- 前一次历史包 `FantasyCube-1.0.3-*`
- 临时文件、系统缓存、日志、数据库、密钥和证书

## 维护规则

- 版本号保持 `1.0.0`，除非明确升级
- 修改前端源码后必须运行 `npm run build`
- 前端构建后必须同步 `pdf-toolbox-pro/dist/*` 到 `app/static/`
- 不要直接修改压缩后的构建文件
- 不要提交或打包凭据、密钥、数据库、证书私钥
- 新功能优先补测试
