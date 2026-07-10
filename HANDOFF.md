# FantasyCube 1.0.2 — 交接文档

## 快速定位

| 项目 | 值 |
|------|-----|
| 本地路径 | D:\FantasyCube |
| 分支 | master |
| 远程 | https://github.com/ImyoungF/FantasyCube.git |
| 最新 commit | 9f95781 — 1.0.2 optimized |
| 线上 | https://fantasycube.top (1.0.2) |
| Python venv | D:\FantasyCube\.venv-1.0.2 |
| 前端源 | D:\FantasyCube\pdf-toolbox-pro |
| 前端构建产物 | D:\FantasyCube\app\static |

## 环境变量

FANTASYCUBE_API_TOKEN=xxxx          # 线上必设 (>=24字符)
FANTASYCUBE_REQUIRE_AUTH=1         # 强制认证
FANTASYCUBE_HOST=127.0.0.1         # 本地可跳过认证
FANTASYCUBE_TRUST_PROXY=1          # 反代后启用

## 本地工具路径

| 工具 | 路径 |
|------|------|
| Python 3.14 | D:\FantasyCube\.venv-1.0.2\Scripts\python.exe |
| Node 26 / npm 11 | D:\APP\node.js\ |
| Ghostscript | D:\APP\Ghostscript\gs10.05.0\bin\gswin64c.exe |
| LibreOffice | C:\Program Files\LibreOffice\program\soffice.exe |
| Tesseract | C:\Program Files\Tesseract-OCR\tesseract.exe |

## 快速启动

`powershell
cd D:\FantasyCube
.\.venv-1.0.2\Scripts\Activate.ps1
C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe;C:\Users\19791\.codex\tmp\arg0\codex-arg0dIkMgj;C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\dotnet\;D:\APP\Bandizip\;C:\Program Files\NVIDIA Corporation\NVIDIA App\NvDLISR;D:\OpenClaw\git\Git\cmd;C:\Users\19791\AppData\Local\Microsoft\WindowsApps;C:\Users\19791\AppData\Roaming\npm;D:\openclaw\npm-global\bin;D:\OpenClaw environment\git\Git\bin;D:\OpenClaw environment\git\Git\cmd;D:\OpenClaw environment\node.js;C:\Program Files (x86)\NVIDIA Corporation\PhysX\Common;C:\Program Files\PowerToys\DSCModules\;D:\APP\Github CLI\;D:\APP\node.js\;C:\Program Files\Git\cmd;C:\Program Files\Docker\Docker\resources\bin;C:\Users\19791\AppData\Roaming\Programs\Zero Install;D:\openclaw\data;C:\Users\19791\AppData\Local\Python\bin;D:\APP\ffmpeg\ffmpeg-8.1.1-essentials_build\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin;D:\APP\VScode\Microsoft VS Code\bin;C:\Users\19791\.fly\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe;C:\Users\19791\AppData\Local\OpenAI\Codex\bin\ada252862d154cdd;C:\Program Files\WindowsApps\OpenAI.Codex_26.616.5445.0_x64__2p2nqsd0c76g0\app\resources = "D:\APP\Ghostscript\gs10.05.0\bin;C:\Program Files\LibreOffice\program;C:\Program Files\Tesseract-OCR;" + C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe;C:\Users\19791\.codex\tmp\arg0\codex-arg0dIkMgj;C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\dotnet\;D:\APP\Bandizip\;C:\Program Files\NVIDIA Corporation\NVIDIA App\NvDLISR;D:\OpenClaw\git\Git\cmd;C:\Users\19791\AppData\Local\Microsoft\WindowsApps;C:\Users\19791\AppData\Roaming\npm;D:\openclaw\npm-global\bin;D:\OpenClaw environment\git\Git\bin;D:\OpenClaw environment\git\Git\cmd;D:\OpenClaw environment\node.js;C:\Program Files (x86)\NVIDIA Corporation\PhysX\Common;C:\Program Files\PowerToys\DSCModules\;D:\APP\Github CLI\;D:\APP\node.js\;C:\Program Files\Git\cmd;C:\Program Files\Docker\Docker\resources\bin;C:\Users\19791\AppData\Roaming\Programs\Zero Install;D:\openclaw\data;C:\Users\19791\AppData\Local\Python\bin;D:\APP\ffmpeg\ffmpeg-8.1.1-essentials_build\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin;D:\APP\VScode\Microsoft VS Code\bin;C:\Users\19791\.fly\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe;C:\Users\19791\AppData\Local\OpenAI\Codex\bin\ada252862d154cdd;C:\Program Files\WindowsApps\OpenAI.Codex_26.616.5445.0_x64__2p2nqsd0c76g0\app\resources
 = "127.0.0.1"
python app/server.py
# → http://127.0.0.1:8082
`

## 测试命令

`powershell
 = "D:\FantasyCube\.venv-1.0.2\Scripts\python.exe"
C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe;C:\Users\19791\.codex\tmp\arg0\codex-arg0dIkMgj;C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\dotnet\;D:\APP\Bandizip\;C:\Program Files\NVIDIA Corporation\NVIDIA App\NvDLISR;D:\OpenClaw\git\Git\cmd;C:\Users\19791\AppData\Local\Microsoft\WindowsApps;C:\Users\19791\AppData\Roaming\npm;D:\openclaw\npm-global\bin;D:\OpenClaw environment\git\Git\bin;D:\OpenClaw environment\git\Git\cmd;D:\OpenClaw environment\node.js;C:\Program Files (x86)\NVIDIA Corporation\PhysX\Common;C:\Program Files\PowerToys\DSCModules\;D:\APP\Github CLI\;D:\APP\node.js\;C:\Program Files\Git\cmd;C:\Program Files\Docker\Docker\resources\bin;C:\Users\19791\AppData\Roaming\Programs\Zero Install;D:\openclaw\data;C:\Users\19791\AppData\Local\Python\bin;D:\APP\ffmpeg\ffmpeg-8.1.1-essentials_build\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin;D:\APP\VScode\Microsoft VS Code\bin;C:\Users\19791\.fly\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe;C:\Users\19791\AppData\Local\OpenAI\Codex\bin\ada252862d154cdd;C:\Program Files\WindowsApps\OpenAI.Codex_26.616.5445.0_x64__2p2nqsd0c76g0\app\resources = "D:\APP\Ghostscript\gs10.05.0\bin;C:\Program Files\LibreOffice\program;C:\Program Files\Tesseract-OCR;" + C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe;C:\Users\19791\.codex\tmp\arg0\codex-arg0dIkMgj;C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\dotnet\;D:\APP\Bandizip\;C:\Program Files\NVIDIA Corporation\NVIDIA App\NvDLISR;D:\OpenClaw\git\Git\cmd;C:\Users\19791\AppData\Local\Microsoft\WindowsApps;C:\Users\19791\AppData\Roaming\npm;D:\openclaw\npm-global\bin;D:\OpenClaw environment\git\Git\bin;D:\OpenClaw environment\git\Git\cmd;D:\OpenClaw environment\node.js;C:\Program Files (x86)\NVIDIA Corporation\PhysX\Common;C:\Program Files\PowerToys\DSCModules\;D:\APP\Github CLI\;D:\APP\node.js\;C:\Program Files\Git\cmd;C:\Program Files\Docker\Docker\resources\bin;C:\Users\19791\AppData\Roaming\Programs\Zero Install;D:\openclaw\data;C:\Users\19791\AppData\Local\Python\bin;D:\APP\ffmpeg\ffmpeg-8.1.1-essentials_build\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin;D:\APP\VScode\Microsoft VS Code\bin;C:\Users\19791\.fly\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe;C:\Users\19791\AppData\Local\OpenAI\Codex\bin\ada252862d154cdd;C:\Program Files\WindowsApps\OpenAI.Codex_26.616.5445.0_x64__2p2nqsd0c76g0\app\resources
&  -m pytest -v                    # 全部测试
&  -m ruff check app tests scripts # lint
`

## 前端构建

`powershell
cd D:\FantasyCube\pdf-toolbox-pro
C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe;C:\Users\19791\.codex\tmp\arg0\codex-arg0dIkMgj;C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\dotnet\;D:\APP\Bandizip\;C:\Program Files\NVIDIA Corporation\NVIDIA App\NvDLISR;D:\OpenClaw\git\Git\cmd;C:\Users\19791\AppData\Local\Microsoft\WindowsApps;C:\Users\19791\AppData\Roaming\npm;D:\openclaw\npm-global\bin;D:\OpenClaw environment\git\Git\bin;D:\OpenClaw environment\git\Git\cmd;D:\OpenClaw environment\node.js;C:\Program Files (x86)\NVIDIA Corporation\PhysX\Common;C:\Program Files\PowerToys\DSCModules\;D:\APP\Github CLI\;D:\APP\node.js\;C:\Program Files\Git\cmd;C:\Program Files\Docker\Docker\resources\bin;C:\Users\19791\AppData\Roaming\Programs\Zero Install;D:\openclaw\data;C:\Users\19791\AppData\Local\Python\bin;D:\APP\ffmpeg\ffmpeg-8.1.1-essentials_build\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin;D:\APP\VScode\Microsoft VS Code\bin;C:\Users\19791\.fly\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe;C:\Users\19791\AppData\Local\OpenAI\Codex\bin\ada252862d154cdd;C:\Program Files\WindowsApps\OpenAI.Codex_26.616.5445.0_x64__2p2nqsd0c76g0\app\resources = "D:\APP\node.js;" + C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe;C:\Users\19791\.codex\tmp\arg0\codex-arg0dIkMgj;C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\dotnet\;D:\APP\Bandizip\;C:\Program Files\NVIDIA Corporation\NVIDIA App\NvDLISR;D:\OpenClaw\git\Git\cmd;C:\Users\19791\AppData\Local\Microsoft\WindowsApps;C:\Users\19791\AppData\Roaming\npm;D:\openclaw\npm-global\bin;D:\OpenClaw environment\git\Git\bin;D:\OpenClaw environment\git\Git\cmd;D:\OpenClaw environment\node.js;C:\Program Files (x86)\NVIDIA Corporation\PhysX\Common;C:\Program Files\PowerToys\DSCModules\;D:\APP\Github CLI\;D:\APP\node.js\;C:\Program Files\Git\cmd;C:\Program Files\Docker\Docker\resources\bin;C:\Users\19791\AppData\Roaming\Programs\Zero Install;D:\openclaw\data;C:\Users\19791\AppData\Local\Python\bin;D:\APP\ffmpeg\ffmpeg-8.1.1-essentials_build\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin;D:\APP\VScode\Microsoft VS Code\bin;C:\Users\19791\.fly\bin;C:\Users\19791\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe;C:\Users\19791\AppData\Local\OpenAI\Codex\bin\ada252862d154cdd;C:\Program Files\WindowsApps\OpenAI.Codex_26.616.5445.0_x64__2p2nqsd0c76g0\app\resources
npm ci --ignore-scripts
npm run lint
npm run build
# 同步到 app/static:
python D:\FantasyCube\scripts\build_frontend.py
`

## Docker

`powershell
cd D:\FantasyCube
docker build -t fantasycube:1.0.2 .
docker run --rm -p 8082:8082 -e FANTASYCUBE_API_TOKEN="your-token-24chars" fantasycube:1.0.2
# 浏览器打开 http://127.0.0.1:8082 → Token 登录页
`

## 测试结果 (Windows)

pytest: 45 passed, 1 skipped (veraPDF 未安装)
Ruff: All checks passed
ESLint: PASS
Vite: 1802 modules, 345 kB / gzip 105 kB
npm audit: 0 vulnerabilities
Bandit (app): Medium/High 0

## 本对话改动摘要

- tests/test_optimization_hardening.py: POSIX mode-bit 仅限 POSIX
- tests/test_second_release.py: LibreOffice 测试改为 mock 子进程
- Dockerfile: 添加 USTC Debian 镜像源
- daemon.json: 配置 docker.m.daocloud.io 镜像

## 未完成项

- Ghostscript 压缩测试集成验证（已安装但未深度测试）
- Windows BAT 原生启停验证（仅静态审查）
