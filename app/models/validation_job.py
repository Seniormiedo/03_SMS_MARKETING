"""
Validation Job Model - Manages batch validation jobs for platforms
"""

import enum
import uuid
from typing import Any, Optional

from sqlalchemy import ARRAY, CheckConstraint, Column, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.sql import func

from app.models.base import BaseModel


class JobStatus(str, enum.Enum):
    """Status of validation job"""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class JobPriority(int, enum.Enum):
    """Job priority levels"""

    URGENT = 1
    HIGH = 2
    NORMAL = 5
    LOW = 8
    BATCH = 10


class ValidationJob(BaseModel):
    """Validation job tracking for batch operations"""

    __tablename__ = "validation_jobs"

    # Job identification
    job_uuid = Column(
        UUID(as_uuid=True),
        nullable=False,
        default=uuid.uuid4,
        unique=True,
        index=True,
        comment="Unique UUID for job identification",
    )

    # Job configuration
    name = Column(String(200), nullable=False, comment="Human-readable job name")
    description = Column(Text, nullable=True, comment="Job description and notes")
    platforms = Column(
        ARRAY(String),
        nullable=False,
        default=[],
        comment="Platforms to validate (instagram, whatsapp, etc.)",
    )

    # Contact selection
    contact_filters = Column(
        JSONB, nullable=True, default={}, comment="Filters used to select contacts"
    )
    max_contacts = Column(
        Integer,
        nullable=False,
        default=1000,
        comment="Maximum number of contacts to process",
    )
    contact_ids = Column(
        ARRAY(Integer), nullable=True, comment="Specific contact IDs to process"
    )

    # Celery task tracking
    celery_task_id = Column(
        String(255), nullable=True, comment="Celery task ID for background processing"
    )

    # Job status
    status = Column(
        String(20),
        nullable=False,
        default=JobStatus.QUEUED.value,
        index=True,
        comment="Current job status",
    )
    progress_percentage = Column(
        Integer, nullable=False, default=0, comment="Progress percentage (0-100)"
    )
    current_step = Column(String(100), nullable=True, comment="Current processing step")

    # Results tracking
    total_contacts = Column(
        Integer, nullable=False, default=0, comment="Total contacts to process"
    )
    processed_contacts = Column(
        Integer, nullable=False, default=0, comment="Contacts processed so far"
    )
    successful_validations = Column(
        Integer, nullable=False, default=0, comment="Successful validations"
    )
    failed_validations = Column(
        Integer, nullable=False, default=0, comment="Failed validations"
    )
    skipped_validations = Column(
        Integer, nullable=False, default=0, comment="Skipped validations"
    )

    # Instagram-specific metrics
    instagram_active_found = Column(
        Integer, nullable=False, default=0, comment="Instagram active accounts found"
    )
    instagram_inactive_found = Column(
        Integer, nullable=False, default=0, comment="Instagram inactive accounts found"
    )
    instagram_errors = Column(
        Integer, nullable=False, default=0, comment="Instagram validation errors"
    )
    instagram_rate_limited = Column(
        Integer, nullable=False, default=0, comment="Instagram rate limited requests"
    )

    # Processing configuration
    batch_size = Column(
        Integer, nullable=False, default=25, comment="Batch size for processing"
    )
    max_concurrent = Column(
        Integer, nullable=False, default=5, comment="Maximum concurrent validations"
    )
    retry_attempts = Column(
        Integer, nullable=False, default=3, comment="Number of retry attempts"
    )
    rate_limit_per_minute = Column(
        Integer, nullable=False, default=100, comment="Rate limit per minute"
    )

    # Timing and estimation
    estimated_duration_minutes = Column(
        Integer, nullable=True, comment="Estimated duration in minutes"
    )
    started_at = Column(
        DateTime(timezone=True), nullable=True, index=True, comment="When job started"
    )
    completed_at = Column(
        DateTime(timezone=True), nullable=True, comment="When job completed"
    )
    last_activity_at = Column(
        DateTime(timezone=True), nullable=True, comment="Last activity timestamp"
    )

    # User and source tracking
    created_by = Column(
        String(100),
        nullable=False,
        default="system",
        comment="User who created the job",
    )
    created_via = Column(
        String(50), nullable=False, default="web", comment="Source of job creation"
    )
    priority = Column(
        Integer,
        nullable=False,
        default=JobPriority.NORMAL.value,
        comment="Job priority (1=urgent, 10=low)",
    )

    # Results and errors
    results_summary = Column(
        JSONB, nullable=True, default={}, comment="Summary of job results"
    )
    error_details = Column(Text, nullable=True, comment="Detailed error information")
    warnings = Column(
        ARRAY(Text), nullable=True, default=[], comment="Warning messages"
    )

    # Instagram job integration
    instagram_job_ids = Column(
        ARRAY(String),
        nullable=True,
        default=[],
        comment="External Instagram API job IDs",
    )
    external_job_reference = Column(
        String(200), nullable=True, comment="External system job reference"
    )

    # Timestamps (explicit override of BaseModel for compatibility)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
        comment="When job was created",
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        comment="When job was last updated",
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "progress_percentage >= 0 AND progress_percentage <= 100",
            name="ck_progress_valid",
        ),
        CheckConstraint(
            "status IN ('QUEUED', 'RUNNING', 'PAUSED', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="ck_status_values",
        ),
        CheckConstraint("priority >= 1 AND priority <= 10", name="ck_priority_range"),
        CheckConstraint("total_contacts >= 0", name="ck_total_contacts_positive"),
        CheckConstraint(
            "processed_contacts >= 0", name="ck_processed_contacts_positive"
        ),
        CheckConstraint("batch_size > 0", name="ck_batch_size_positive"),
        CheckConstraint("max_concurrent > 0", name="ck_max_concurrent_positive"),
        CheckConstraint("retry_attempts >= 0", name="ck_retry_attempts_positive"),
    )

    @property
    def is_active(self) -> bool:
        """Check if job is currently active"""
        return self.status in [JobStatus.QUEUED.value, JobStatus.RUNNING.value]

    @property
    def is_completed(self) -> bool:
        """Check if job is completed"""
        return self.status in [
            JobStatus.COMPLETED.value,
            JobStatus.FAILED.value,
            JobStatus.CANCELLED.value,
        ]

    @property
    def success_rate(self) -> float:
        """Calculate success rate of validations"""
        total_attempted = self.successful_validations + self.failed_validations
        if total_attempted == 0:
            return 0.0
        return self.successful_validations / total_attempted

    @property
    def instagram_success_rate(self) -> float:
        """Calculate Instagram-specific success rate"""
        total_instagram = self.instagram_active_found + self.instagram_inactive_found
        if total_instagram == 0:
            return 0.0
        return self.instagram_active_found / total_instagram

    @property
    def estimated_completion(self) -> Optional[str]:
        """Estimate completion time based on current progress"""
        if not self.started_at or self.progress_percentage == 0:
            return None

        from datetime import datetime, timedelta

        elapsed = datetime.utcnow() - self.started_at
        if self.progress_percentage >= 100:
            return "Completed"

        # Calculate estimated remaining time
        progress_rate = self.progress_percentage / elapsed.total_seconds()
        remaining_progress = 100 - self.progress_percentage
        remaining_seconds = (
            remaining_progress / progress_rate if progress_rate > 0 else 0
        )

        estimated_finish = datetime.utcnow() + timedelta(seconds=remaining_seconds)
        return estimated_finish.isoformat()

    def update_progress(
        self, processed: int, successful: int, failed: int, skipped: int
    ):
        """Update job progress"""
        self.processed_contacts = processed
        self.successful_validations = successful
        self.failed_validations = failed
        self.skipped_validations = skipped

        if self.total_contacts > 0:
            self.progress_percentage = min(
                100, int((processed / self.total_contacts) * 100)
            )

        self.last_activity_at = func.now()

    def update_instagram_metrics(
        self, active: int, inactive: int, errors: int, rate_limited: int
    ):
        """Update Instagram-specific metrics"""
        self.instagram_active_found = active
        self.instagram_inactive_found = inactive
        self.instagram_errors = errors
        self.instagram_rate_limited = rate_limited

    def mark_started(self):
        """Mark job as started"""
        self.status = JobStatus.RUNNING.value
        self.started_at = func.now()
        self.last_activity_at = func.now()

    def mark_completed(self, success: bool = True):
        """Mark job as completed"""
        if success:
            self.status = JobStatus.COMPLETED.value
        else:
            self.status = JobStatus.FAILED.value

        self.completed_at = func.now()
        self.progress_percentage = 100 if success else self.progress_percentage

    def mark_cancelled(self):
        """Mark job as cancelled"""
        self.status = JobStatus.CANCELLED.value
        self.completed_at = func.now()

    def to_summary_dict(self) -> dict[str, Any]:
        """Get summary dictionary for API responses"""
        return {
            "job_uuid": str(self.job_uuid),
            "name": self.name,
            "status": self.status,
            "progress_percentage": self.progress_percentage,
            "current_step": self.current_step,
            "total_contacts": self.total_contacts,
            "processed_contacts": self.processed_contacts,
            "successful_validations": self.successful_validations,
            "failed_validations": self.failed_validations,
            "success_rate": self.success_rate,
            "instagram_metrics": {
                "active_found": self.instagram_active_found,
                "inactive_found": self.instagram_inactive_found,
                "errors": self.instagram_errors,
                "rate_limited": self.instagram_rate_limited,
                "success_rate": self.instagram_success_rate,
            },
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat()
            if self.completed_at
            else None,
            "estimated_completion": self.estimated_completion,
            "created_by": self.created_by,
            "priority": self.priority,
        }

    def __repr__(self):
        return (
            f"<ValidationJob(uuid={self.job_uuid}, "
            f"status={self.status}, progress={self.progress_percentage}%)>"
        )
