# AGENTS.md — FantasyCube AI Agent 操作指南

## 项目概述

FantasyCube 是一个本地 PDF 工具箱，React 19 前端 + Flask 后端。AI Agent 可以通过本文档快速理解项目结构和操作规范。

## 技术栈

| 层 | 技术 | 版本 |
|----|------|------|
| 前端 | React + Vite + TailwindCSS + Zustand | 19 / 8 / 4 / 5 |
| 后端 | Flask + Waitress | 3.x |
| PDF 引擎 | pypdf, PyMuPDF, pdfplumber, pypdfium2, reportlab | 最新 |
| OCR | Tesseract (pytesseract) + OCRmyPDF (可选) | — |
| 压缩 | Ghostscript（可选）+ 内置无损优化 | — |
| 测试 | pytest | 最新 |

## 项目结构详解

```
FantasyCube/
├── app/                              # Flask 后端（不要改动入口文件名）
│   ├── server.py                     # 入口，注册蓝图 + 静态文件服务
│   ├── utils.py                      # 核心 PDF 处理函数（工具函数库）
│   ├── compression_engine.py         # 智能压缩引擎（多候选 + 质量守门）
│   ├── job_store.py                  # SQLite 任务持久化（原子领取）
│   ├── job_worker.py                 # 隔离 Worker 子进程管理
│   ├── job_operations.py             # 任务执行逻辑（OCR/修复/压缩/PDFA）
│   ├── blueprints/                   # API 路由模块
│   │   ├── system.py                 # 系统/健康/文档/静态
│   │   ├── general.py                # 页面编辑（合并/拆分/旋转/裁剪）
│   │   ├── security.py               # 安全（水印/加密/涂抹/隐私）
│   │   ├── convert.py                # 格式转换
│   │   ├── misc.py                   # 杂项（页码/压缩/图片提取/去空白）
│   │   └── jobs.py                   # 统一任务 API（/api/v1/jobs）
│   └── static/                       # 前端构建产物（dist/ 同步）
│
├── pdf-toolbox-pro/                  # React 前端（Vite 项目）
│   ├── src/
│   │   ├── App.jsx                   # 根组件（三阶段：Cover → Crossing → App）
│   │   ├── index.css                 # 全局样式（CSS 变量 + 动画）
│   │   ├── components/               # UI 组件
│   │   │   ├── Cover.jsx             # 3D 立方体启动封面
│   │   │   ├── Sidebar.jsx           # 左侧工具导航（分类 + 搜索）
│   │   │   ├── HomeScreen.jsx        # 工具首页（卡片网格）
│   │   │   ├── Workspace.jsx         # 工具操作区路由
│   │   │   ├── PipelinePanel.jsx     # 批量流水线面板
│   │   │   ├── MessagePanel.jsx      # 留言板
│   │   │   ├── Visual*.jsx           # 各工具可视化组件
│   │   │   └── BrandLogo.jsx         # Logo 组件
│   │   ├── data/
│   │   │   ├── tools.js              # 工具定义数组 + 分类列表
│   │   │   └── icons.jsx             # SVG 图标映射
│   │   ├── hooks/                    # useAPI, usePagePreview
│   │   ├── stores/                   # Zustand（file/pipeline/theme）
│   │   └── utils/                    # format.js
│   └── vite.config.js                # 代理 /api → localhost:8082
│
├── tests/                            # pytest 测试套件
│   ├── conftest.py                   # 共享 fixtures
│   ├── test_core_regressions.py      # 核心功能回归
│   ├── test_background_jobs.py       # 任务系统
│   ├── test_quality_compression.py   # 压缩引擎
│   ├── test_second_release.py        # Office/PDFA/工作流
│   └── test_core_fixes.py            # 独立 smoke test
│
├── integration/                      # 补丁文件 + 模块报告
├── deploy/                           # 部署脚本
├── pytest.ini                        # pytest 配置
└── README.md                         # 项目说明
```

## 代码规范

### Python（后端）

- 所有新蓝图放在 `app/blueprints/`，在 `server.py` 中注册
- PDF 处理工具函数放在 `app/utils.py` 或新建专用模块
- 新任务类型：在 `job_operations.py` 添加执行函数，在 `jobs.py` 注册路由
- 环境变量以 `FANTASYCUBE_` 为前缀
- 端点格式：`/api/v1/{module}/{action}`

### React（前端）

- 新工具：在 `src/data/tools.js` 的 `TOOLS` 数组中添加条目
- 工具定义格式：
  ```js
  { id: "toolId", prefix: "blueprint", name: "工具名", desc: "描述",
    icon: "🛠", cat: "分类", ep: "endpoint-name" }
  ```
- 可视化组件：命名 `Visual{Name}.jsx`，在 `Workspace.jsx` 中注册
- 样式：使用 `src/index.css` 中的 CSS 变量（`--blue`, `--ink`, `--canvas` 等）
- 状态管理：使用 `src/stores/` 中的 Zustand stores
- 侧边栏工具项不再渲染 `desc` 描述文字（已移除，仅保留标题和图标）

### 通用规则

- 版本号保持 `1.0.0`，除非明确要求升级
- 修改前端后必须 `npm run build` 并同步到 `app/static/`
- 不要修改压缩后的构建文件，只修改源码
- 不要提交凭据、密钥或服务器地址
- 新增功能务必添加测试

## 如何添加一个新工具

### 1. 定义工具（前端）

在 `pdf-toolbox-pro/src/data/tools.js` 的 `TOOLS` 数组添加：

```js
{ id: "myTool", prefix: "misc", name: "我的工具", desc: "工具描述",
  icon: "🔧", cat: "提取分析", ep: "my-endpoint", c: 5 },
```

### 2. 创建 API 端点（后端）

在对应蓝图文件（如 `blueprints/misc.py`）添加：

```python
@misc_bp.route("/api/v1/misc/my-endpoint", methods=["POST"])
def my_endpoint():
    files = get_files("fileInput")
    # ... 处理逻辑
    return _send_attachment(output, "result.pdf")
```

### 3. 创建可视化组件（前端）

```jsx
// components/VisualMyTool.jsx
export default function VisualMyTool({ files, onBack }) {
  // 使用 Workspace 模式
}
```

在 `Workspace.jsx` 中注册路由。

### 4. 添加测试

在 `tests/` 中添加对应测试文件。

## 构建和部署

```bash
# 前端构建
cd pdf-toolbox-pro && npm run build

# 同步到 Flask 静态目录
rm -rf ../app/static/assets
cp -R dist/* ../app/static/

# 启动后端
cd ../app && python server.py
```

## 可用的 npm 脚本

```bash
npm run dev      # 开发服务器（localhost:5173）
npm run build    # 生产构建
npm run lint     # ESLint 检查
```

## 测试命令

```bash
pytest -v                           # 全部测试
pytest tests/test_background_jobs.py -v  # 单文件
python tests/test_core_fixes.py     # 独立 smoke test
```

## AI Agent 操作规则

1. **优先修改源码，不要只修改构建产物**
2. **新增功能时，在 AGENTS.md 相关章节更新文档**
3. **遵循已有代码风格**：Python 用类型提示、React 用函数组件 + Hooks
4. **前端构建命令**：`cd pdf-toolbox-pro && npm run build`
5. **同步静态资源**：`rm -rf app/static/assets && cp -R pdf-toolbox-pro/dist/* app/static/`
6. **版本号**：始终保持在 `1.0.0`
7. **搜索工具**：优先使用 `rg` 进行全文搜索
8. **不要提交**：`node_modules`、`.venv`、`__pycache__`、凭据、数据库文件
