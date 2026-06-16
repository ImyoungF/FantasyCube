# 任务中心模块报告

## 修改文件

- `app/job_store.py`
- `app/blueprints/jobs.py`
- `app/server.py`
- `pdf-toolbox-pro/src/components/TaskCenter.jsx`
- `pdf-toolbox-pro/src/utils/jobApi.js`

## 实现

SQLite 持久化任务；支持排队、启动、运行、取消、完成、失败、过期；支持取消、重试、历史、下载和删除。任务由 SQLite 事务原子领取，并使用 `attempt`、`parent_id` 记录重试链。

## 依赖

新增 `psutil>=5.9`，用于监控 Worker 进程树内存。

## 数据库变化

新增 `jobs` 表；默认数据库为用户数据目录的 `jobs.sqlite3`。

## API 变化

新增 `/api/v1/jobs` 统一创建/查询接口及任务生命周期接口。

## 测试

`test_job_history_contains_submitted_task`、`test_generic_job_protocol`、`test_cancel_queued_job_and_retry`、`test_expired_job_files_are_removed`、`test_job_claim_is_atomic`。

## 已知问题

进度为阶段级，不是所有底层引擎的逐页精确进度。
