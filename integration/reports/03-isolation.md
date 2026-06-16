# 隔离与安全模块报告

## 修改文件

- `app/job_store.py`
- `app/job_worker.py`
- `app/utils.py`
- `app/server.py`

## 实现

- 每个重任务使用独立 Python 子进程。
- POSIX CPU、文件描述符、输出大小和 Core Dump 限制。
- psutil 监控整个进程树内存。
- 墙钟超时后终止进程组。
- 默认禁止 Worker 创建 Python 网络 Socket。
- 并发数量由 SQLite 全局任务状态控制。
- 任务文件按 TTL 自动清理。
- 测试模式和显式环境变量可关闭 HTTP 限流，避免任务轮询被 429 误伤。

## 数据变化

持久化数据库迁移到用户可写目录；任务输入/输出保留在临时目录。

## 测试

取消、过期清理、非法上传和原子领取均已覆盖。

## 已知问题

Python Socket 拦截无法约束外部原生工具；这不是完整恶意文件沙箱。公网场景仍需容器、非 root、无网络和只读根文件系统。
