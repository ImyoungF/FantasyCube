# OCR 模块报告

## 修改文件

- `app/job_worker.py`
- `app/blueprints/jobs.py`
- `app/requirements-advanced.txt`
- `pdf-toolbox-pro/src/components/VisualAsyncJob.jsx`

## 实现

优先 OCRmyPDF；不存在时使用 Tesseract、pypdfium2 和 pypdf 生成可搜索 PDF。支持语言、纠偏、自动旋转、跳过已有文字页、优化级别和 PDF/PDF-A 输出选择。

## 依赖

基础依赖已有 `pytesseract`、`pypdfium2`。高级依赖新增 `ocrmypdf>=16.0`；系统需安装 Tesseract，并按 OCRmyPDF 平台要求安装外部工具。

## API 变化

`POST /api/v1/jobs/ocr`，或 `POST /api/v1/jobs` 且 `operation=ocr`。

## 测试

`test_ocr_job_when_engine_available`：当前环境使用 `/usr/bin/tesseract` 回退模式完成 OCR，并验证输出存在可搜索文字层。

## 已知问题

回退模式会栅格化 OCR 页面，不支持 PDF/A；默认 `chi_sim+eng` 需要本机安装对应语言数据。
