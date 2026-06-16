# PDF 修复模块报告

## 修改文件

- `app/job_worker.py`
- `app/blueprints/jobs.py`
- `app/requirements-advanced.txt`

## 实现

优先用 pikepdf/qpdf 重建对象、交叉引用和对象流，并按选项线性化；缺少 pikepdf 时使用 PyMuPDF 清理无效对象、压缩流并重新保存。输出完成后重新打开并验证页数。

## API 变化

`POST /api/v1/jobs/repair`，或统一接口 `operation=repair`。

## 测试

`test_repair_job_end_to_end` 验证异步状态、下载和输出页数。

## 已知问题

PyMuPDF 回退模式不提供真正线性化；加密 PDF 需先解密。
