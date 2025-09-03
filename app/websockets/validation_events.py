"""
WebSocket Events for Validation Jobs
"""

import logging
from datetime import datetime
from typing import Any, Optional

from app.websockets.connection_manager import connection_manager

logger = logging.getLogger(__name__)


class ValidationEventEmitter:
    """Emits real-time events for validation jobs"""

    @staticmethod
    async def emit_job_created(job_id: str, job_data: dict[str, Any]):
        """Emit event when a validation job is created"""
        event = {
            "type": "job_created",
            "job_id": job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "name": job_data.get("name"),
                "status": "QUEUED",
                "total_contacts": job_data.get("total_contacts", 0),
                "platforms": job_data.get("platforms", []),
                "created_by": job_data.get("created_by"),
            },
        }

        await connection_manager.broadcast_to_job(job_id, event)
        await connection_manager.broadcast_to_all(
            {**event, "type": "global_job_created"}
        )

        logger.info(f"Emitted job_created event for job {job_id}")

    @staticmethod
    async def emit_job_started(job_id: str, job_data: dict[str, Any]):
        """Emit event when a validation job starts processing"""
        event = {
            "type": "job_started",
            "job_id": job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "status": "RUNNING",
                "started_at": job_data.get("started_at"),
                "current_step": job_data.get("current_step", "Iniciando validación..."),
                "estimated_duration": job_data.get("estimated_duration_minutes"),
            },
        }

        await connection_manager.broadcast_to_job(job_id, event)
        logger.info(f"Emitted job_started event for job {job_id}")

    @staticmethod
    async def emit_job_progress(job_id: str, progress_data: dict[str, Any]):
        """Emit real-time progress updates"""
        event = {
            "type": "job_progress",
            "job_id": job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "progress_percentage": progress_data.get("progress_percentage", 0),
                "processed_contacts": progress_data.get("processed_contacts", 0),
                "total_contacts": progress_data.get("total_contacts", 0),
                "successful_validations": progress_data.get(
                    "successful_validations", 0
                ),
                "failed_validations": progress_data.get("failed_validations", 0),
                "current_step": progress_data.get("current_step"),
                "processing_rate": progress_data.get("processing_rate", 0),
                "estimated_time_remaining": progress_data.get(
                    "estimated_time_remaining"
                ),
            },
        }

        await connection_manager.broadcast_to_job(job_id, event)
        logger.debug(
            f"Emitted job_progress event for job {job_id}: {progress_data.get('progress_percentage', 0)}%"
        )

    @staticmethod
    async def emit_job_completed(job_id: str, result_data: dict[str, Any]):
        """Emit event when a validation job completes"""
        event = {
            "type": "job_completed",
            "job_id": job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "status": result_data.get("status", "COMPLETED"),
                "completed_at": result_data.get("completed_at"),
                "total_contacts": result_data.get("total_contacts", 0),
                "successful_validations": result_data.get("successful_validations", 0),
                "failed_validations": result_data.get("failed_validations", 0),
                "processing_time": result_data.get("processing_time"),
                "success_rate": result_data.get("success_rate", 0),
            },
        }

        await connection_manager.broadcast_to_job(job_id, event)
        await connection_manager.broadcast_to_all(
            {**event, "type": "global_job_completed"}
        )

        logger.info(f"Emitted job_completed event for job {job_id}")

    @staticmethod
    async def emit_job_failed(job_id: str, error_data: dict[str, Any]):
        """Emit event when a validation job fails"""
        event = {
            "type": "job_failed",
            "job_id": job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "status": "FAILED",
                "failed_at": error_data.get("failed_at"),
                "error_message": error_data.get("error_message"),
                "error_code": error_data.get("error_code"),
                "processed_contacts": error_data.get("processed_contacts", 0),
                "successful_validations": error_data.get("successful_validations", 0),
            },
        }

        await connection_manager.broadcast_to_job(job_id, event)
        await connection_manager.broadcast_to_all(
            {**event, "type": "global_job_failed"}
        )

        logger.error(
            f"Emitted job_failed event for job {job_id}: {error_data.get('error_message')}"
        )

    @staticmethod
    async def emit_validation_batch_completed(job_id: str, batch_data: dict[str, Any]):
        """Emit event when a batch of validations is completed"""
        event = {
            "type": "batch_completed",
            "job_id": job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "batch_id": batch_data.get("batch_id"),
                "batch_size": batch_data.get("batch_size", 0),
                "successful": batch_data.get("successful", 0),
                "failed": batch_data.get("failed", 0),
                "processing_time": batch_data.get("processing_time"),
                "current_progress": batch_data.get("current_progress", 0),
            },
        }

        await connection_manager.broadcast_to_job(job_id, event)
        logger.debug(
            f"Emitted batch_completed event for job {job_id}, batch {batch_data.get('batch_id')}"
        )

    @staticmethod
    async def emit_system_notification(
        notification_data: dict[str, Any], job_id: Optional[str] = None
    ):
        """Emit system-wide notifications"""
        event = {
            "type": "system_notification",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "level": notification_data.get(
                    "level", "info"
                ),  # info, warning, error, success
                "title": notification_data.get("title"),
                "message": notification_data.get("message"),
                "category": notification_data.get("category", "system"),
                "action_required": notification_data.get("action_required", False),
                "auto_dismiss": notification_data.get("auto_dismiss", True),
                "duration": notification_data.get("duration", 5000),
            },
        }

        if job_id:
            event["job_id"] = job_id
            await connection_manager.broadcast_to_job(job_id, event)
        else:
            await connection_manager.broadcast_to_all(event)

        logger.info(
            f"Emitted system_notification: {notification_data.get('title')} - {notification_data.get('level')}"
        )


# Global event emitter instance
validation_events = ValidationEventEmitter()


# Helper functions for easy access
async def emit_validation_progress(job_id: str, progress_data: dict[str, Any]):
    """Helper function to emit validation progress"""
    await validation_events.emit_job_progress(job_id, progress_data)


async def emit_validation_completed(job_id: str, result_data: dict[str, Any]):
    """Helper function to emit validation completion"""
    await validation_events.emit_job_completed(job_id, result_data)
