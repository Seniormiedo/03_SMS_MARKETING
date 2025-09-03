"""
Validation Schemas - Pydantic models for validation endpoints

This module contains all Pydantic schemas used for validation
endpoints in both simple and real implementations.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# === JOB CREATION AND MANAGEMENT ===


class ValidationJobCreate(BaseModel):
    """Schema for creating a new validation job"""

    name: str = Field(..., description="Human-readable job name")
    description: Optional[str] = Field(None, description="Job description")
    platforms: List[str] = Field(
        default=["instagram"], description="Platforms to validate"
    )
    max_contacts: int = Field(default=10000, description="Maximum contacts to process")
    filters: Optional[Dict[str, Any]] = Field(
        None, description="Contact filters", alias="contact_filters"
    )
    batch_size: int = Field(default=100, description="Batch size for processing")
    max_concurrent: int = Field(
        default=20, description="Maximum concurrent validations"
    )
    priority: int = Field(default=5, description="Job priority (1=urgent, 10=low)")
    only_unvalidated: bool = Field(
        default=True, description="Only process unvalidated contacts"
    )

    class Config:
        allow_population_by_field_name = True


class ValidationJobResponse(BaseModel):
    """Schema for validation job information"""

    job_uuid: str = Field(..., description="Unique job identifier")
    name: str = Field(..., description="Job name")
    status: str = Field(..., description="Current job status")
    progress_percentage: float = Field(..., description="Progress percentage (0-100)")
    current_step: Optional[str] = Field(None, description="Current processing step")
    total_contacts: int = Field(..., description="Total contacts to process")
    processed_contacts: int = Field(..., description="Contacts processed so far")
    successful_validations: int = Field(..., description="Successful validations")
    failed_validations: int = Field(..., description="Failed validations")
    started_at: Optional[datetime] = Field(None, description="When job started")
    completed_at: Optional[datetime] = Field(None, description="When job completed")
    estimated_completion: Optional[str] = Field(
        None, description="Estimated completion time"
    )
    created_by: str = Field(default="dashboard", description="Who created the job")


# === JOB PROGRESS AND MONITORING ===


class ContactProgress(BaseModel):
    """Progress information for contact processing"""

    total_contacts: int
    processed_contacts: int
    successful_validations: int
    failed_validations: int
    remaining_contacts: int


class PlatformProgress(BaseModel):
    """Progress information for platform validations"""

    instagram: Optional[Dict[str, int]] = None
    whatsapp: Optional[Dict[str, int]] = None
    facebook: Optional[Dict[str, int]] = None
    google: Optional[Dict[str, int]] = None


class LeadScoringProgress(BaseModel):
    """Progress information for lead scoring"""

    total_scores_updated: int
    average_instagram_score: float
    high_value_leads_found: int


class SystemMetrics(BaseModel):
    """System performance metrics"""

    processing_rate: int  # contacts per minute
    estimated_time_remaining: str
    memory_usage: int  # percentage
    cpu_usage: int  # percentage


class ValidationJobProgress(BaseModel):
    """Comprehensive job progress information"""

    job_info: ValidationJobResponse
    contact_progress: ContactProgress
    platform_progress: PlatformProgress
    lead_scoring: LeadScoringProgress
    system_metrics: SystemMetrics


# === PLATFORM STATISTICS ===


class PlatformStatistic(BaseModel):
    """Statistics for a single platform"""

    platform: str
    total_validations: int
    valid_count: int
    valid_rate: float
    avg_score: float


class LeadScoringStatistics(BaseModel):
    """Lead scoring statistics"""

    total_scored_contacts: int
    average_score: float
    tier_distribution: Dict[str, int]
    average_platform_count: float


class InstagramSpecificStats(BaseModel):
    """Instagram-specific validation statistics"""

    active_count: int
    active_rate: float
    error_count: int
    rate_limited_count: int


class PlatformValidationStats(BaseModel):
    """Comprehensive platform validation statistics"""

    platform: str
    days: int
    platform_statistics: List[PlatformStatistic]
    lead_scoring_statistics: LeadScoringStatistics
    instagram_specific: Optional[InstagramSpecificStats] = None


# === SYSTEM HEALTH ===


class SystemHealthResponse(BaseModel):
    """System health check response"""

    status: str = Field(..., description="Overall system status")
    message: str = Field(..., description="Human-readable status message")
    details: Optional[Dict[str, Any]] = Field(
        None, description="Detailed health information"
    )


# === BATCH VALIDATION ===


class BatchValidationRequest(BaseModel):
    """Request for batch validation"""

    phone_numbers: List[str] = Field(
        ..., description="List of phone numbers to validate"
    )
    platform: str = Field(
        default="instagram", description="Platform to validate against"
    )
    batch_size: int = Field(default=50, description="Batch size for processing")
    priority: str = Field(default="normal", description="Job priority")


class ValidationResult(BaseModel):
    """Individual validation result"""

    phone_number: str
    is_valid: bool
    platform_active: bool
    confidence_score: float
    validation_timestamp: str
    error: Optional[str] = None


class BatchValidationResults(BaseModel):
    """Results from batch validation"""

    job_id: str
    total_processed: int
    successful_validations: int
    failed_validations: int
    success_rate: float
    results: List[ValidationResult]
    processing_completed_at: str
