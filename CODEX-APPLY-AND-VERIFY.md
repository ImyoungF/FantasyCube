# FantasyCube 1.0.2 补丁：Codex 严格执行手册

本手册用于把 **FantasyCube 1.0.1 hardened** 升级到 **1.0.2 optimized**。不要根据摘要手工重写代码；必须应用统一补丁并执行全部门禁。

## 0. 执行规则

1. 在 1.0.1 hardened 源码根目录执行，根目录应同时包含 `app/`、`pdf-toolbox-pro/`、`tests/` 和 `package_review.py`。
2. 先备份或创建 Git 分支。工作区存在未提交修改时，先停止并报告，不要覆盖用户改动。
3. 不允许删除、跳过或弱化测试来获得“通过”。
4. 任一命令失败时立即停止，保留完整输出；不得只反馈“基本完成”。
5. Docker、Windows 原生 BAT 或在线审计因环境不可用而未执行时，必须明确写成“未验证”，不能写“通过”。

## 1. 校验并应用补丁

把 `FantasyCube-1.0.2-optimization.patch` 放到源码根目录的上一级，然后执行：

```bash
git status --short
git apply --check ../FantasyCube-1.0.2-optimization.patch
git apply --whitespace=nowarn ../FantasyCube-1.0.2-optimization.patch
```

应用后必须确认关键文件存在：

```bash
test -f scripts/verify_release.py
test -f scripts/smoke_test.py
test -f pdf-toolbox-pro/src/components/AuthGate.jsx
test -f pdf-toolbox-pro/src/utils/apiFetch.js
test -f pdf-toolbox-pro/src/data/tools.js
test -f pdf-toolbox-pro/src/data/icons.jsx
```

Windows PowerShell 可使用：

```powershell
git status --short
git apply --check ..\FantasyCube-1.0.2-optimization.patch
git apply --whitespace=nowarn ..\FantasyCube-1.0.2-optimization.patch
```

## 2. 建立干净的 Python 环境

Linux/macOS：

```bash
python3 -m venv .venv-1.0.2
. .venv-1.0.2/bin/activate
python -m pip install --upgrade pip
python -m pip install -r app/requirements.lock.txt
python -m pip install -r app/requirements-dev.txt
```

Windows PowerShell：

```powershell
py -3.12 -m venv .venv-1.0.2
.\.venv-1.0.2\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r app\requirements.lock.txt
python -m pip install -r app\requirements-dev.txt
```

不要复用装有其他项目包的虚拟环境。

## 3. 执行完整发布门禁

联网环境：

```bash
python scripts/verify_release.py --install-frontend --online-audit
```

离线环境：

```bash
python scripts/verify_release.py --install-frontend
```

预期结果必须全部满足：

- Python compile：通过
- ESLint：通过
- Vite build：通过，约 1802 个模块
- pytest：`46 passed`
- Ruff：`All checks passed!`
- Bandit：无 Medium/High
- `bash -n deploy/deploy.sh`：通过（有 Bash 的平台）
- 真实服务 smoke test：`health 1.0.2, merged 2 pages`
- 两次源码打包 SHA-256 完全相同
- `package_review.py --verify`：通过
- 在线审计启用时：`npm audit` 不得有 high/critical

## 4. 单独复核关键安全行为

### 非回环地址必须有 Token

```bash
FANTASYCUBE_HOST=0.0.0.0 FANTASYCUBE_API_TOKEN= python app/server.py
```

该命令必须拒绝启动。

### 本机模式正常启动

```bash
FANTASYCUBE_HOST=127.0.0.1 PORT=8082 python app/server.py
```

访问：

```text
http://127.0.0.1:8082/api/v1/health
```

必须返回版本 `1.0.2`。

### Docker 直接运行

仅当 Docker 可用时执行：

```bash
docker build -t fantasycube:1.0.2 .
docker volume create fantasycube-data
docker run --rm -p 8082:8082 \
  -e FANTASYCUBE_API_TOKEN='replace-with-at-least-24-random-characters' \
  -v fantasycube-data:/data \
  fantasycube:1.0.2
```

浏览器必须显示 Token 输入页；输入相同 Token 后任务 API 和下载应正常工作。不得把后端端口无认证暴露到公网。

## 5. 生成正式源码包

Linux/macOS：

```bash
SOURCE_DATE_EPOCH=1700000000 \
python package_review.py \
  --output ../FantasyCube-1.0.2-optimized-source.zip \
  --manifest ../FantasyCube-1.0.2-SOURCE_PACKAGE_MANIFEST.txt
python package_review.py --verify ../FantasyCube-1.0.2-optimized-source.zip
sha256sum ../FantasyCube-1.0.2-optimized-source.zip
```

PowerShell：

```powershell
$env:SOURCE_DATE_EPOCH='1700000000'
python package_review.py --output ..\FantasyCube-1.0.2-optimized-source.zip --manifest ..\FantasyCube-1.0.2-SOURCE_PACKAGE_MANIFEST.txt
python package_review.py --verify ..\FantasyCube-1.0.2-optimized-source.zip
Get-FileHash ..\FantasyCube-1.0.2-optimized-source.zip -Algorithm SHA256
```

解压正式包后，再在全新目录至少执行一次：

```bash
python scripts/verify_release.py --install-frontend
```

## 6. Codex 最终反馈模板

Codex 只能在取得真实命令结果后填写：

```text
补丁应用：PASS / FAIL
Python compile：PASS / FAIL
pytest：46 passed / 实际结果
Ruff：PASS / FAIL
Bandit Medium/High：0 / 实际结果
ESLint：PASS / FAIL
Vite build：PASS / FAIL
npm audit high/critical：0 / 未执行 / 实际结果
真实服务 smoke test：PASS / FAIL
确定性打包：PASS / FAIL
ZIP verify：PASS / FAIL
Docker build：PASS / 未执行 / FAIL
Windows BAT 原生测试：PASS / 未执行 / FAIL
最终 ZIP SHA-256：<实际值>
未验证项目：<明确列出>
```

禁止使用“应该没问题”“大概通过”“已全部解决”等没有命令证据的表述。
