# 1.3.0 集成材料

## 有序补丁

从 `FantasyCube-fixed-1.2.1` 建立 Git 仓库后执行（基线部分源码使用 CRLF，因此保留 `--keep-cr`）：

```bash
git am --keep-cr integration/patches/*.patch
```

补丁顺序：

1. 后台任务、隔离 Worker、OCR 与 PDF 修复。
2. React 任务中心及无依赖静态兼容面板。
3. pytest 回归测试。
4. 文档和模块报告。

## 单文件补丁

不需要保留提交历史时：

```bash
git apply integration/FantasyCube-1.2.1-to-1.3.0.patch
```

## 模块报告

`integration/reports/` 分别记录任务中心、OCR、隔离安全、PDF 修复、测试集成的文件、依赖、API、数据库变化和已知问题。

## 集成提交

```text
8e81ff5 feat(jobs): add isolated OCR and PDF repair runtime
2d816fb feat(ui): add task center and async OCR repair tools
850bb76 test: cover background jobs and core PDF regressions
最终提交 docs: add first release handoff and module reports
```

提交哈希来自交付时的临时集成仓库；应用 format-patch 后本地哈希可能不同。
