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

必须满足：

- Python compile：通过
- pytest：`51 passed` 或更多，失败为 0
- Ruff：通过
- Bandit：Medium/High 为 0
- ESLint：通过
- Vite build：通过
- `bash -n deploy/deploy.sh`：通过（平台有 Bash 时）
- smoke test：health 返回 `1.0.0`，PDF 合并 2 页
- 两次源码包 SHA-256 一致
- `package_review.py --verify`：通过
- 在线审计启用时，npm high/critical 为 0

Windows 测试不得整项跳过。只允许把 POSIX mode-bit 断言放入 `if os.name == "posix"`，LibreOffice 单元测试必须 mock 进程边界而不是依赖 Unix shebang。

## 4. 公网安全行为复核

### 公网模式必须配置独立密钥

以下命令必须拒绝启动：

```bash
FANTASYCUBE_PUBLIC_MODE=1 \
FANTASYCUBE_HOST=0.0.0.0 \
FANTASYCUBE_API_TOKEN='replace-with-24-random-characters' \
FANTASYCUBE_SESSION_SECRET='' \
python app/server.py
```

配置不同的三类凭据后才能启动：

```bash
FANTASYCUBE_PUBLIC_MODE=1 \
FANTASYCUBE_HOST=0.0.0.0 \
FANTASYCUBE_API_TOKEN='<user-api-token>' \
FANTASYCUBE_ADMIN_TOKEN='<different-admin-token>' \
FANTASYCUBE_SESSION_SECRET='<at-least-32-random-characters>' \
FANTASYCUBE_SESSION_COOKIE_SECURE=1 \
python app/server.py
```

不得复用用户 API Token 作为管理员 Token。

### 匿名会话隔离

使用两个独立 cookie jar：

1. 会话 A 创建任务。
2. 会话 B 查询 A 的任务 ID、下载、取消、重试、删除。
3. B 的所有操作必须返回 404，任务列表不得出现 A 的任务。
4. Cookie 必须带 `HttpOnly`、`SameSite=Lax`；生产 HTTPS 必须带 `Secure`。

### 管理员权限分离

- 用户 API Token 调用留言删除接口必须返回 403。
- 只有独立管理员 Token 才能删除。
- 公网 Nginx 不得把管理员 Token 自动注入普通请求。

### 法律与文案

确认以下页面可访问：

```text
/privacy
/terms
/robots.txt
/sitemap.xml
/api/docs
```

线上界面不得出现“文件不会上传云端”“全部在本机完成”等与远程处理冲突的承诺。隐私页必须明确文件会上传服务器临时处理、默认保留期限和会话隔离方式。

## 5. Docker 与生产部署

Docker 可用时：

```bash
docker build -t fantasycube:1.0.0 .
docker run --rm -p 8082:8082 \
  -e FANTASYCUBE_PUBLIC_MODE=1 \
  -e FANTASYCUBE_API_TOKEN='<user-api-token>' \
  -e FANTASYCUBE_ADMIN_TOKEN='<different-admin-token>' \
  -e FANTASYCUBE_SESSION_SECRET='<at-least-32-random-characters>' \
  -e FANTASYCUBE_SESSION_COOKIE_SECURE=0 \
  fantasycube:1.0.0
```

生产域名部署后必须另外验证：

- `https://fantasycube.top/` 正常
- `/api/v1/health` 返回 1.0.0
- 未带用户 Token 的受保护 API 返回 401
- 两个浏览器会话任务隔离
- 普通用户不能调用管理员操作
- HTTPS、HSTS、安全响应头和静态缓存正确
- 上传、任务轮询、下载、删除完整可用

## 6. 正式打包

```bash
SOURCE_DATE_EPOCH=1700000000 \
python package_review.py \
  --output ../FantasyCube-1.0.0-public-hardened-source.zip \
  --manifest ../FantasyCube-1.0.0-SOURCE_PACKAGE_MANIFEST.txt
python package_review.py --verify ../FantasyCube-1.0.0-public-hardened-source.zip
sha256sum ../FantasyCube-1.0.0-public-hardened-source.zip
```

正式包解压到全新目录后，必须再次执行一次完整门禁。

## 7. 最终反馈模板

```text
源码包校验：PASS / FAIL
Python compile：PASS / FAIL
pytest：<真实数量> passed, <真实数量> failed, <真实数量> skipped
Ruff：PASS / FAIL
Bandit Medium/High：0 / 实际结果
ESLint：PASS / FAIL
Vite build：PASS / FAIL
npm audit high/critical：0 / 未执行 / 实际结果
真实服务 smoke test：PASS / FAIL
匿名会话隔离：PASS / FAIL
管理员权限分离：PASS / FAIL
确定性打包：PASS / FAIL
ZIP verify：PASS / FAIL
Docker build：PASS / 未执行 / FAIL
Windows BAT 原生测试：PASS / 未执行 / FAIL
生产域名部署验收：PASS / 未执行 / FAIL
最终 ZIP SHA-256：<实际值>
未验证项目：<明确列出>
```

禁止使用“应该没问题”“基本完成”“全部解决”等没有真实命令证据的表述。
