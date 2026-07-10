# Changelog

## [1.0.3] — 2026-06-21

### Public deployment privacy and tenant hardening
- Added signed HttpOnly anonymous browser sessions and bound every background job to an owner.
- Enforced owner checks on task listing, status, download, cancellation, retry, and deletion.
- Separated administrator credentials from the ordinary API token and added per-session queue/storage quotas.
- Replaced misleading local-only copy on the hosted UI and published privacy, terms, robots, sitemap, canonical, and social metadata.
- Hardened the production deployment with HTTPS-only origins, secure session cookies, Nginx API limiting, and immutable asset caching.
- Added regression coverage for cross-session isolation, admin separation, secure cookies, public-mode configuration, and legal pages.

## [1.0.2] — 2026-06-21

### Optimization and release hardening
- Made source packages deterministic, self-verifying, path-safe, and complete, including frontend `src/data` modules.
- Moved job files into a private persistent data directory and added queue, disk, free-space, history, and retention limits.
- Added browser Bearer-token authentication for direct Docker deployments and authenticated Blob downloads.
- Sanitized worker failures, prevented multipart parsing in the rate limiter, and improved Windows child-process cleanup.
- Added bounded preview pagination, adaptive task polling, lazy-loaded tool modules, Blob URL cleanup, and streaming ZIP generation.
- Added atomic frontend synchronization and a single release-verification command with 46 regression tests.

## [1.0.1] — 2026-06-21

### Security and reliability
- Removed automatic Cloudflare Tunnel startup and switched Windows scripts to PID-scoped process management.
- Added request IDs, sanitized error responses, API bearer authentication, origin checks, upload validation, and workload limits.
- Rebuilt the Docker and deployment paths, restored the production frontend build, and added reproducible Python dependency locks.
- Added security regression tests and cross-platform source packaging.

## [1.0.0] — 2026-06-16

### 首次开源发布

FantasyCube 是一个完全在本机运行的 PDF 工具箱，React 19 前端 + Flask 后端。

#### 核心功能

- **27 种 PDF 工具**：合并、拆分、旋转、裁剪、水印、加密、涂抹、OCR、格式转换...
- **智能压缩**：4 种模式 + 多候选竞赛 + 清晰度守门
- **任务中心**：异步队列、进度跟踪、取消/重试、自动过期
- **自动化流水线**：拖拽组合处理步骤，一键批量执行
- **隐私清理**：扫描并移除隐藏元数据、注释、链接
- **Office 高保真转换**：LibreOffice 集成
- **PDF/A 归档**：Ghostscript + veraPDF 验证

#### 技术架构

- React 19 + Vite 8 + TailwindCSS 4 + Zustand 前端
- Flask + 5 蓝图 25+ REST 端点后端
- 隔离 Worker 子进程：并发限制、超时、内存保护
- SQLite 持久化任务状态
- 完整 pytest 测试套件（29 项）

#### 系统要求

- Python 3.10+
- Node.js 18+（仅前端开发需要）
- 可选：Tesseract、Ghostscript、LibreOffice
