# 贡献指南

感谢你对 FantasyCube 的关注！无论是报告 bug、提出功能建议还是提交代码，都非常欢迎。

## 行为准则

本项目遵循贡献者公约。请保持友善和尊重。

## 如何贡献

### 报告 Bug

1. 在 [Issues](https://github.com/ImyoungF/FantasyCube/issues) 中搜索，确认 bug 未被报告过
2. 使用 **Bug 报告** 模板创建新 issue
3. 包含：操作系统、Python 版本、复现步骤、期望行为、实际行为

### 提出功能建议

1. 使用 **功能请求** 模板
2. 描述你希望解决的问题和使用场景
3. 如果可能，描述你期望的 API 或 UI 交互

### 提交代码

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/your-feature`
3. 遵循代码规范（见 [AGENTS.md](AGENTS.md)）
4. 添加测试
5. 确保测试通过：`pytest -v`
6. 确保前端可构建：`cd pdf-toolbox-pro && npm run build`
7. 提交：`git commit -m "feat: 添加某某功能"`
8. 推送并创建 Pull Request

### 代码规范

- **Python**：类型提示、docstring、4 空格缩进
- **React**：函数组件 + Hooks、CSS 变量、组件命名 `Visual*.jsx`
- **API**：端点格式 `/api/v1/{module}/{action}`
- **提交信息**：使用约定式提交（`feat:`、`fix:`、`docs:`、`test:`）

### 开发环境

```bash
# 后端
cd app
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt

# 前端
cd pdf-toolbox-pro
npm ci
npm run dev
```

### 测试

```bash
pytest -v                          # 全部测试
pytest tests/test_background_jobs.py -v  # 单文件
python tests/test_core_fixes.py    # 独立 smoke test
```

## 给 AI Agent 的说明

本项目包含完整的 [AGENTS.md](AGENTS.md)，AI 编程助手可以直接读取并遵循其中的规范。如果你使用 AI 辅助开发，将项目交给 Agent 即可。
