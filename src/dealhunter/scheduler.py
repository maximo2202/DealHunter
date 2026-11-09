import logging
from typing import Callable, Optional
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.executors.pool import ThreadPoolExecutor
from loguru import logger

from .core.models import FilterRule
from .core.storage import storage


class DealHunterScheduler:
    def __init__(self, max_concurrent: int = 2):
        self.max_concurrent = max_concurrent
        self.scheduler = BackgroundScheduler(
            executors={'default': ThreadPoolExecutor(max_concurrent)},
            job_defaults={'coalesce': True, 'max_instances': 1},
            timezone='UTC',
        )
        self._job_func: Optional[Callable[[FilterRule], None]] = None

    def set_job_function(self, func: Callable[[FilterRule], None]):
        self._job_func = func

    def add_or_update_rule(self, rule: FilterRule):
        job_id = f"rule_{rule.id}"
        trigger = CronTrigger.from_crontab(rule.schedule, timezone='UTC')

        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)

        if rule.active and self._job_func:
            self.scheduler.add_job(
                self._job_func,
                trigger=trigger,
                args=[rule],
                id=job_id,
                name=f"DealHunter: {rule.id}",
                replace_existing=True,
            )
            logger.info(f"Scheduled rule: {rule.id} with cron '{rule.schedule}'")

    def remove_rule(self, rule_id: str):
        job_id = f"rule_{rule_id}"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed scheduled rule: {rule_id}")

    def start(self):
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Scheduler started")

    def shutdown(self, wait: bool = True):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=wait)
            logger.info("Scheduler stopped")

    def get_jobs(self):
        return self.scheduler.get_jobs()


scheduler = DealHunterScheduler()