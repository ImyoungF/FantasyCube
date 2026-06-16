# 测试与集成报告

## 测试文件

- `tests/conftest.py`：使用独立临时数据目录和数据库。
- `tests/test_background_jobs.py`：任务系统、OCR、修复和生命周期。
- `tests/test_core_regressions.py`：1.2.1 核心修复回归和静态任务面板。
- `tests/test_core_fixes.py`：保留命令行烟雾测试。

## 执行结果

```text
14 passed
```

附加检查：

```text
python -m compileall -q app        通过
node --check app/static/first-release.js  通过
```

## 前端集成

React 源码已加入任务中心。由于执行环境无法重新获取 npm 包，主 Vite bundle 未重新生成；交付中加入无依赖静态兼容面板并通过 Flask 路由测试，保证部署后可立即创建和管理任务。

## 回归范围

加密、拆分全部、去空白页、页面尺寸、水印、页码、真正涂抹、预览、任务历史、统一 API、取消、重试、过期清理、原子领取、OCR、修复和静态面板。
