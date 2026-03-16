"""后台任务管理器。

这个模块专门负责管理内存中的后台任务状态。
把任务管理从 `main.py` 拆出来的原因是：
1. 回测任务和数据同步任务都需要相同的生命周期管理。
2. 后端接口层只关心“创建任务、读取状态”，不应该承担线程同步细节。
3. 测试时可以直接操作管理器，验证状态流转是否正确。
"""

from __future__ import annotations

from datetime import datetime
from threading import Lock, Thread
from uuid import uuid4

from backend import config
from backend.models import BacktestJobStatus, DataSyncJobStatus, JobStatus


class BacktestJobStore:
    """内存回测任务仓库。"""

    def __init__(self, retention_seconds: int = config.BACKTEST_JOB_RETENTION_SECONDS) -> None:
        self._jobs: dict[str, BacktestJobStatus] = {}
        self._lock = Lock()
        self.retention_seconds = retention_seconds

    def create(self, total_instances: int = 0, message: str = "排队中") -> BacktestJobStatus:
        """创建回测任务。"""

        self._prune_expired_jobs()
        now = datetime.now().isoformat()
        job = BacktestJobStatus(
            job_id=uuid4().hex,
            status=JobStatus.QUEUED,
            total_instances=total_instances,
            message=message,
            created_at=now,
        )
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> BacktestJobStatus | None:
        """读取任务状态。"""

        self._prune_expired_jobs()
        with self._lock:
            return self._jobs.get(job_id)

    def update_running(
        self,
        job_id: str,
        *,
        progress: float,
        completed_instances: int,
        total_instances: int,
        message: str,
    ) -> BacktestJobStatus | None:
        """更新运行中回测任务。"""

        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = JobStatus.RUNNING
            job.progress = progress
            job.completed_instances = completed_instances
            job.total_instances = total_instances
            job.message = message
            return job

    def complete(self, job_id: str, result, message: str) -> BacktestJobStatus | None:
        """将任务标记为完成。"""

        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = JobStatus.COMPLETED
            job.progress = 100.0
            job.completed_instances = job.total_instances
            job.result = result
            job.message = message
            job.finished_at = datetime.now().isoformat()
            return job

    def fail(self, job_id: str, error: str) -> BacktestJobStatus | None:
        """将任务标记为失败。"""

        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = JobStatus.FAILED
            job.error = error
            job.message = "回测失败"
            job.finished_at = datetime.now().isoformat()
            return job

    def _prune_expired_jobs(self) -> None:
        """清理超过保留窗口的已结束任务。

        这里不主动清理运行中的任务，因为用户久置页面后仍然需要用同一个 job_id 恢复查询。
        """

        now = datetime.now()
        with self._lock:
            expired_job_ids = []
            for job_id, job in self._jobs.items():
                if job.status not in {JobStatus.COMPLETED, JobStatus.FAILED} or not job.finished_at:
                    continue
                finished_at = datetime.fromisoformat(job.finished_at)
                if (now - finished_at).total_seconds() > self.retention_seconds:
                    expired_job_ids.append(job_id)
            for job_id in expired_job_ids:
                self._jobs.pop(job_id, None)


class DataSyncJobStore:
    """内存数据同步任务仓库。"""

    def __init__(self) -> None:
        self._jobs: dict[str, DataSyncJobStatus] = {}
        self._lock = Lock()

    def create(self, total_stocks: int = 0, message: str = "排队中") -> DataSyncJobStatus:
        """创建数据同步任务。"""

        now = datetime.now().isoformat()
        job = DataSyncJobStatus(
            job_id=uuid4().hex,
            status=JobStatus.QUEUED,
            total_stocks=total_stocks,
            message=message,
            created_at=now,
        )
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> DataSyncJobStatus | None:
        """读取同步任务状态。"""

        with self._lock:
            return self._jobs.get(job_id)

    def update_running(
        self,
        job_id: str,
        *,
        progress: float,
        completed_stocks: int,
        total_stocks: int,
        current_stock: str | None,
        message: str,
    ) -> DataSyncJobStatus | None:
        """更新运行中的同步任务。"""

        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = JobStatus.RUNNING
            job.progress = progress
            job.completed_stocks = completed_stocks
            job.total_stocks = total_stocks
            job.current_stock = current_stock
            job.message = message
            return job

    def complete(self, job_id: str, message: str) -> DataSyncJobStatus | None:
        """将同步任务标记为完成。"""

        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = JobStatus.COMPLETED
            job.progress = 100.0
            job.completed_stocks = job.total_stocks
            job.current_stock = None
            job.message = message
            job.finished_at = datetime.now().isoformat()
            return job

    def fail(self, job_id: str, error: str) -> DataSyncJobStatus | None:
        """将同步任务标记为失败。"""

        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = JobStatus.FAILED
            job.error = error
            job.message = "数据同步失败"
            job.finished_at = datetime.now().isoformat()
            return job


def start_daemon_thread(target, *, name: str, args: tuple[object, ...] = ()) -> Thread:
    """用后台线程启动任务。

    后台任务的目标是“不要阻塞接口返回”，因此这里统一用 daemon 线程。
    这样即使用户关闭服务进程，也不会因为后台线程阻止退出。
    """

    thread = Thread(target=target, name=name, args=args, daemon=True)
    thread.start()
    return thread


backtest_job_store = BacktestJobStore()
data_sync_job_store = DataSyncJobStore()
