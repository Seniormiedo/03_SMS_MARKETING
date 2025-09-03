"""
Celery configuration for SMS Marketing Workers
"""

import os

from kombu import Queue

# Broker settings
broker_url = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/0")
result_backend = os.getenv("CELERY_RESULT_BACKEND", "redis://redis:6379/0")

# Task settings
task_serializer = "json"
accept_content = ["json"]
result_serializer = "json"
timezone = "UTC"
enable_utc = True

# Worker settings
worker_prefetch_multiplier = 1
worker_max_tasks_per_child = 1000
task_track_started = True
task_time_limit = 30 * 60  # 30 minutes
task_soft_time_limit = 25 * 60  # 25 minutes

# Result settings
result_expires = 3600  # 1 hour

# Queue definitions
task_queues = (
    Queue("default", routing_key="default"),
    Queue("validation", routing_key="validation"),
    Queue("retry_validation", routing_key="retry_validation"),
    Queue("notifications", routing_key="notifications"),
)

# Task routing
task_routes = {
    "app.workers.validation_tasks.*": {"queue": "validation"},
    "app.workers.retry_validation_tasks.*": {"queue": "retry_validation"},
    "app.workers.retry_validation_batch_tasks.*": {"queue": "retry_validation"},
    "app.workers.notification_tasks.*": {"queue": "notifications"},
    "app.workers.tasks.*": {"queue": "default"},
}

# Default queue settings
task_default_queue = "default"
task_default_exchange = "default"
task_default_exchange_type = "direct"
task_default_routing_key = "default"
