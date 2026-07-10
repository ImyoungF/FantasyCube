# FantasyCube（幻想魔方）项目完整移交文档

生成日期：2026-06-15
状态：代码审查已修复（第1批+第2批），前端构建通过，后端编译通过

---

## 一、项目概况

FantasyCube 是一个 PDF 工具箱桌面/Web 应用，21 个工具，7 大分类。
技术栈：Python Flask 后端 + React 19 / Vite 8 / TailwindCSS 4 前端。

---

## 二、完整目录结构

D:\个人AI工作站\
├── app/                              # 后端
│   ├── server.py                     # Flask 入口
│   ├── utils.py                      # 工具函数（PDF处理、页码解析、错误处理、文件大小限制）
│   ├── requirements.txt              # Python 依赖（缺 docx/openpyxl/pptx）
│   ├── FantasyCube.spec              # PyInstaller 打包配置
│   ├── Dockerfile                    # Docker 构建
│   ├── icon.ico / icon.png
│   ├── messages.db                   # 留言板 SQLite（参数化查询，无SQL注入）
│   ├── 启动FantasyCube.bat
│   ├── blueprints/                   # API 蓝图
│   │   ├── __init__.py
│   │   ├── general.py                # 页面编辑（9端点）
│   │   ├── security.py               # 安全保护（6端点）
│   │   ├── convert.py                # 格式转换（6端点）
│   │   ├── misc.py                   # 杂项（4端点）
│   │   └── system.py                 # 系统路由（静态/健康检查/留言板/API文档）
│   ├── static/                       # 前端构建产物
│   └── tesseract/                    # Tesseract OCR（中文语言包）
│
├── pdf-toolbox-pro/                  # React 前端源码
│   ├── package.json                  # react 19, vite 8, tailwindcss 4, zustand, react-dropzone, lucide-react
│   ├── vite.config.js                # 端口 5173, proxy /api → localhost:8082
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx                   # 三阶段：Cover → Crossing → App
│       ├── index.css                 # CSS 变量 + 动画
│       ├── components/
│       │   ├── Cover.jsx             # 封面（3D cube + 动画背景）
│       │   ├── HomeScreen.jsx        # 首页（工具网格 + 推荐卡片）
│       │   ├── Sidebar.jsx           # 侧边栏（搜索 + 分类 + 流水线/留言板）
│       │   ├── Workspace.jsx         # 工具路由（18个可视化 + 3个通用）
│       │   ├── DropZone.jsx
│       │   ├── ParameterForm.jsx
│       │   ├── PipelinePanel.jsx     # 流水线
│       │   ├── MessagePanel.jsx      # 留言板
│       │   ├── CountUp.jsx / ShowcaseCard.jsx
│       │   ├── VisualShared.jsx      # 共享 TopBar/Body
│       │   ├── VisualCrop.jsx        # 可视化裁剪
│       │   ├── VisualPageTools.jsx   # 旋转/提取/删除（3组件）
│       │   ├── VisualMoreTools.jsx   # 拆分/水印（2组件）
│       │   ├── VisualMergeCompress.jsx # 合并/压缩（2组件）
│       │   ├── VisualExtraTools.jsx  # re-export
│       │   ├── VisualPageNumbers.jsx # 页码
│       │   ├── VisualRedact.jsx      # 涂抹
│       │   ├── VisualPdfToImages.jsx # PDF转图片
│       │   ├── VisualImagesToPdf.jsx # 图片转PDF
│       │   ├── VisualPdfToWord.jsx   # PDF转Word 🆕
│       │   ├── VisualPdfToExcel.jsx  # PDF转Excel 🆕
│       │   ├── VisualPdfToText.jsx   # PDF转文本 🆕
│       │   ├── VisualExtractImages.jsx # 提取图片 🆕
│       │   ├── VisualRemoveBlanks.jsx  # 去空白页 🆕
│       │   └── VisualPdfInfo.jsx     # PDF信息 🆕
│       ├── data/
│       │   ├── tools.js              # 21工具定义 + 7分类
│       │   └── icons.jsx             # SVG 图标
│       ├── hooks/
│       │   ├── useAPI.js             # API 调用
│       │   └── usePagePreview.js     # PDF 预览加载（base64）
│       ├── stores/
│       │   ├── fileStore.js          # Zustand 文件管理
│       │   ├── pipelineStore.js      # Zustand 流水线
│       │   └── themeStore.js         # Zustand 主题（已实现但未实际使用）
│       └── utils/
│           └── format.js             # 文件大小格式化
│
├── test_apis.py                      # API 集成测试
├── test-pdfs/                        # 测试 PDF
└── Dockerfile                        # 根 Docker

---

## 三、后端 API 架构（25个端点）

### general.py（9个）
| 端点 | 功能 | 前端工具 |
|------|------|---------|
| /api/v1/general/merge-pdfs | 合并PDF | merge |
| /api/v1/general/split-pages | 拆分PDF | split |
| /api/v1/general/rotate-multi | 多页旋转（可视化用） | rotate（VisualRotate） |
| /api/v1/general/rotate-pdf | 统一旋转 | rotate（通用Workspace） |
| /api/v1/general/crop | 裁剪 | crop |
| /api/v1/general/remove-pages | 删除页面 | removePages |
| /api/v1/general/extract-pages | 提取页面 | extractPages |
| /api/v1/general/preview-all-pages | 整本预览（base64） | 可视化组件 |
| /api/v1/general/preview-page | 首页预览 | VisualCrop |

### security.py（6个）
| 端点 | 功能 | 前端工具 |
|------|------|---------|
| /api/v1/security/add-watermark | 加水印 | watermark |
| /api/v1/security/add-password | 加密（拒绝空密码） | encrypt |
| /api/v1/security/remove-password | 解密 | decrypt |
| /api/v1/security/redact | 文字涂抹（⚠ cosmetic only） | redact |
| /api/v1/security/redact-area | 区域涂抹（可视化用） | redact（VisualRedact） |
| /api/v1/security/get-info-on-pdf | PDF信息 | getInfo |

### convert.py（6个）
| 端点 | 功能 | 前端工具 |
|------|------|---------|
| /api/v1/convert/pdf/img | PDF→图片（DPI上限300） | pdfToImages |
| /api/v1/convert/img/pdf | 图片→PDF | imagesToPdf |
| /api/v1/convert/file/pdf | Office→PDF | officeToPdf |
| /api/v1/convert/pdf/word | PDF→Word | pdfToWord |
| /api/v1/convert/pdf/xlsx | PDF→Excel | pdfToExcel |
| /api/v1/convert/pdf/text | PDF→文本 | pdfToText |

### misc.py（4个）
| 端点 | 功能 | 前端工具 |
|------|------|---------|
| /api/v1/misc/add-page-numbers | 添加页码 | addPageNumbers |
| /api/v1/misc/compress-pdf | 压缩 | compress |
| /api/v1/misc/extract-images | 提取图片 | extractImages |
| /api/v1/misc/remove-blanks | 去空白页（检查图片+文字） | removeBlanks |

### 全局配置
- MAX_FILE_SIZE = 100MB（在 get_files() 中强制检查）
- 临时文件使用 UUID 命名，防路径穿越
- 错误处理器：413/404/500

---

## 四、21 个前端工具完整映射

| # | ID | 名称 | 分类 | 端点 | 可视化组件 |
|---|-----|------|------|------|-----------|
| 1 | merge | 合并PDF | 页面编辑 | merge-pdfs | VisualMerge |
| 2 | split | 拆分PDF | 页面编辑 | split-pages | VisualSplit |
| 3 | rotate | 旋转PDF | 页面编辑 | rotate-pdf/rotate-multi | VisualRotate |
| 4 | crop | 裁剪PDF | 页面编辑 | crop | VisualCrop |
| 5 | removePages | 删除页面 | 页面编辑 | remove-pages | VisualDelete |
| 6 | extractPages | 提取页面 | 页面编辑 | extract-pages | VisualExtract |
| 7 | watermark | 添加水印 | 水印标记 | add-watermark | VisualWatermark |
| 8 | addPageNumbers | 添加页码 | 水印标记 | add-page-numbers | VisualPageNumbers |
| 9 | encrypt | 加密PDF | 安全保护 | add-password | 通用Workspace |
| 10 | decrypt | 解密PDF | 安全保护 | remove-password | 通用Workspace |
| 11 | redact | 涂抹修订 | 安全保护 | redact/redact-area | VisualRedact |
| 12 | pdfToImages | PDF转图片 | 格式转换 | pdf/img | VisualPdfToImages |
| 13 | imagesToPdf | 图片转PDF | 格式转换 | img/pdf | VisualImagesToPdf |
| 14 | officeToPdf | Office转PDF | 格式转换 | file/pdf | 通用Workspace |
| 15 | pdfToWord | PDF转Word | 格式转换 | pdf/word | VisualPdfToWord 🆕 |
| 16 | pdfToExcel | PDF转Excel | 格式转换 | pdf/xlsx | VisualPdfToExcel 🆕 |
| 17 | pdfToText | PDF转纯文本 | 格式转换 | pdf/text | VisualPdfToText 🆕 |
| 18 | compress | 压缩PDF | 压缩修复 | compress-pdf | VisualCompress |
| 19 | extractImages | 提取图片 | 提取分析 | extract-images | VisualExtractImages 🆕 |
| 20 | getInfo | PDF信息 | 提取分析 | get-info-on-pdf | VisualPdfInfo 🆕 |
| 21 | removeBlanks | 去空白页 | 效率工具 | remove-blanks | VisualRemoveBlanks 🆕 |

---

## 五、审查修复记录（2026-06-15）

### 已修复（第1批+第2批）
| 编号 | 问题 | 修复 |
|------|------|------|
| CR-01 | 6个default import与named export冲突 | 改为命名导入 |
| CR-03 | useDropzone在条件return之后（Hooks规则） | Hooks移到路由之前 |
| CR-02 | 区域涂抹写入plain dict导致AttributeError | 改用DictionaryObject |
| CR-05 | 默认密码123456 | 拒绝空密码 |
| CR-04 | 提取/删除/拆分页码参数名不一致（pages/splitAfter→pageNumbers） | 前端对齐后端 |
| CR-04 | 页码参数startNumber→firstPage | 前端+后端对齐 |
| CR-04 | 位置参数从6个简化为bottom/top | 对齐后端实现 |
| CR-06 | pdfToImages/pageNumbers、imagesToPdf/fitOption、watermark/x,y后端不处理 | 前端移除 |
| CR-07 | compress/optimizeLevel后端不读取 | 前端移除 |
| CR-09 | MAX_FILE_SIZE代码存在但未生效 | get_files()中强制检查 |
| CR-12 | page_range_spec: 0-2→[-1,0,1], 3-1→[], x→ValueError | clamp到0, 拒绝反转,捕获异常 |
| CR-10 | extract_images循环异常吞掉 | 改用list(page.images.keys())+双重try |
| CR-11 | remove-blanks只检查文字层 | 增加page.images检查 |
| - | DPI无上限 | pdf_to_img上限300 |
| - | 4个Visual*文件编码乱码 | VisualPageNumbers/PdfToImages/ImagesToPdf/Redact重写 |

### 未修复（需后续处理）
- 真正的涂抹修订需要PyMuPDF（当前是覆盖层，原文仍可提取）
- Docker/依赖配置不一致（requirements.txt缺少docx/openpyxl/pptx）
- CI、自动化测试、README缺失
- 组件架构可优化（大量Visual*重复代码）
- Object URL泄漏、请求取消、流水线错误处理
- themeStore未使用、无障碍缺失

---

## 六、运行命令

```bash
# 前端开发
cd D:\个人AI工作站\pdf-toolbox-pro && npm run dev    # localhost:5173

# 前端构建
npm run build                                          # dist/

# 部署到后端
Copy-Item dist\* D:\个人AI工作站\app\static\ -Recurse -Force

# 后端启动
cd D:\个人AI工作站\app && python server.py             # localhost:8082

# 打包 EXE
python -m PyInstaller FantasyCube.spec --noconfirm
```

---

## 七、关键配置

vite.config.js:
  server: { port: 5173, proxy: { '/api': 'http://localhost:8082' } }

package.json dependencies:
  react 19.2.6, vite 8.0.12, tailwindcss 4.3.1, zustand 5.0.14,
  react-dropzone 15.0.0, lucide-react 1.18.0, pdfjs-dist 6.0.227

requirements.txt:
  flask>=3.0, flask-cors>=4.0, pypdf>=4.0, pillow>=10.0,
  reportlab>=4.0, pypdfium2>=4.0, pdfplumber>=0.10,
  pytesseract>=0.3, gunicorn>=22.0
  缺失: python-docx, openpyxl, python-pptx（Office转换功能需要）

---

## 八、验证状态

✅ 后端4个蓝图 + utils.py 编译通过
✅ 前端 npm run build 成功（60模块，0错误）
✅ 24项审查修复测试通过
✅ 端点总数：25（精确匹配前端21工具 + 2预览 + 2可视化专用）
⚠  Office转换需要安装缺失的Python包
⚠  涂抹功能仅为覆盖层，不可用于真正数据删除

---

## 九、文件清单

### 后端（app/）
- server.py, utils.py, requirements.txt, Dockerfile
- blueprints/__init__.py, general.py, security.py, convert.py, misc.py, system.py
- messages.db

### 前端（pdf-toolbox-pro/）
- package.json, vite.config.js, index.html
- src/main.jsx, src/App.jsx, src/index.css
- src/data/tools.js, src/data/icons.jsx
- src/utils/format.js
- src/hooks/useAPI.js, src/hooks/usePagePreview.js
- src/stores/fileStore.js, src/stores/pipelineStore.js, src/stores/themeStore.js
- src/components/Cover.jsx, HomeScreen.jsx, Sidebar.jsx
- src/components/Workspace.jsx, DropZone.jsx, ParameterForm.jsx
- src/components/PipelinePanel.jsx, MessagePanel.jsx
- src/components/CountUp.jsx, ShowcaseCard.jsx
- src/components/VisualShared.jsx
- src/components/VisualCrop.jsx, VisualPageTools.jsx, VisualMoreTools.jsx
- src/components/VisualMergeCompress.jsx, VisualExtraTools.jsx
- src/components/VisualPageNumbers.jsx, VisualRedact.jsx
- src/components/VisualPdfToImages.jsx, VisualImagesToPdf.jsx
- src/components/VisualPdfToWord.jsx, VisualPdfToExcel.jsx, VisualPdfToText.jsx
- src/components/VisualExtractImages.jsx, VisualRemoveBlanks.jsx, VisualPdfInfo.jsx
