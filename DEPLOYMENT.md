# FantasyCube 部署与运维

本文件是线上部署的唯一权威说明。私钥、AI Key、管理员密码和其他凭据只保存在 `.secrets/` 或服务器受限文件中，不写入本文或版本库。

## 线上服务

- 主站：<https://fantasycube.top>
- 管理员后台：<https://fantasycube.top/admin>
- 健康检查：<https://fantasycube.top/api/v1/health>
- 公网 IP：`47.108.231.127`
- 云服务：阿里云轻量应用服务器（成都）
- SSH 登录：`root@47.108.231.127:22`
- 本机 SSH 别名：`fantasycube-prod`；部署与检查优先使用 `ssh fantasycube-prod`。
- 项目内稳定入口：`./deploy/ssh-production.sh <远程命令>`。该脚本自带私密 SSH 配置，不依赖 `ssh-agent` 或本机 `~/.ssh/config`。
- 本机部署私钥：`.secrets/fantasycube_deploy_ed25519`（仅限本机使用，不得提交或上传）
- 云端密钥对名称：`fantasycube-deploy`

## TLS 证书

- 证书域名：`fantasycube.top`
- 证书由服务器上的 Certbot 管理并自动续期。
- 指定的证书联系邮箱：`1979132341@qq.com`。
- 已于 2026-07-26 向 Certbot/Let's Encrypt 账户提交更新；命令返回成功，但账户查询接口尚未回显邮箱。下次 `certbot renew --dry-run` 或续期后应复查该项，未确认前不要依赖邮件提醒。

## 服务器结构

- 应用目录：`/opt/fantasycube`
- Python 虚拟环境：`/opt/fantasycube/venv`
- 服务：`fantasycube.service`
- 后端绑定：`127.0.0.1:8082`，由 Nginx 提供 HTTPS 反向代理。
- 站点配置：`/etc/nginx/sites-enabled/fantasycube`
- 运行时环境：`/etc/fantasycube.env`，所有者 `root:root`、权限 `0600`。

AI Key 仅保存在 `/etc/fantasycube.env`；管理员密码仅保存为应用数据库哈希。管理员后台不提供用户任务产物下载。

## 本机私密资料

`.secrets/` 已加入 Git 忽略，保存部署私钥等不可提交文件。目录与其中的文件必须保持仅当前用户可读写。

完整的本机部署目标副本保存在 `.secrets/production-deployment.env`。它随加密私密备份保留，但不进入普通源码包；`.secrets/ssh_config` 与 `deploy/ssh-production.sh` 组成不依赖全局 SSH 配置的项目内连接入口。

## 发布流程

1. 在本机执行 `npm run lint`、`npm run build` 和 `pytest -q`。
2. 先在服务器创建 `/opt/fantasycube/releases/` 备份。
3. 同步本地 `app/` 内容到 `/opt/fantasycube/`；不得覆盖 `venv/`、运行时数据或 `/etc/fantasycube.env`。
4. 重启并验证：

```bash
systemctl restart fantasycube
systemctl is-active fantasycube
curl -fsS http://127.0.0.1:8082/api/v1/health
curl -fsS https://fantasycube.top/api/v1/health
```

5. 登录 `https://fantasycube.top/admin` 验证管理员后台。

## 回滚

每次发布前的应用备份位于 `/opt/fantasycube/releases/`。恢复前先停止服务，恢复对应备份后重启 `fantasycube.service`，再依次完成本机和公网健康检查。
