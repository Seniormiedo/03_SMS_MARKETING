"""
Celery application configuration for SMS Marketing Platform
"""

import os

from celery import Celery

from app.core.config import settings

# Create Celery instance
celery_app = Celery(
    "sms_marketing_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.workers.tasks",
        "app.workers.validation_tasks",
        "app.workers.retry_validation_tasks",
        "app.workers.retry_validation_batch_tasks",
        "app.workers.notification_tasks",
    ],
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # 1 hour
    task_routes={
        "app.workers.validation_tasks.*": {"queue": "validation"},
        "app.workers.retry_validation_tasks.*": {"queue": "retry_validation"},
        "app.workers.retry_validation_batch_tasks.*": {"queue": "retry_validation"},
        "app.workers.notification_tasks.*": {"queue": "notifications"},
        "app.workers.tasks.*": {"queue": "default"},
    },
    task_default_queue="default",
    task_default_exchange="default",
    task_default_exchange_type="direct",
    task_default_routing_key="default",
)

# Auto-discover tasks
celery_app.autodiscover_tasks()

if __name__ == "__main__":
    celery_app.start()
