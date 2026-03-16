"""任务仓库测试。"""

from __future__ import annotations

from datetime import datetime, timedelta

from backend.job_manager import BacktestJobStore
from backend.models import JobStatus


def test_backtest_job_store_keeps_recent_completed_jobs() -> None:
    """已完成任务在保留窗口内应继续可查。"""

    store = BacktestJobStore(retention_seconds=3600)
    job = store.create(total_instances=91)
    store.complete(job.job_id, result=None, message="done")

    assert store.get(job.job_id) is not None


def test_backtest_job_store_prunes_expired_completed_jobs() -> None:
    """超过保留窗口的已结束任务应被清理。"""

    store = BacktestJobStore(retention_seconds=1)
    job = store.create(total_instances=91)
    store.complete(job.job_id, result=None, message="done")
    assert store.get(job.job_id) is not None

    store._jobs[job.job_id].finished_at = (datetime.now() - timedelta(seconds=10)).isoformat()
    store._jobs[job.job_id].status = JobStatus.COMPLETED

    assert store.get(job.job_id) is None
