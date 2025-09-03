"""
Platform Validation Model - Stores detailed validation results for each platform
"""

import enum
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import BaseModel


class PlatformType(str, enum.Enum):
    """Supported platforms for validation"""

    WHATSAPP = "whatsapp"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    GOOGLE = "google"
    APPLE = "apple"


class ValidationMethod(str, enum.Enum):
    """Methods used for validation"""

    API = "api"
    SCRAPING = "scraping"
    BULK_CHECK = "bulk_check"
    MANUAL = "manual"


class PlatformValidation(BaseModel):
    """Platform validation results for contacts"""

    __tablename__ = "platform_validations"

    # Relationships
    contact_id = Column(
        Integer,
        ForeignKey("contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Reference to contact being validated",
    )
    contact = relationship("Contact", back_populates="platform_validations")

    # Job relationship
    validation_job_id = Column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        comment="Reference to validation job if validated in batch",
    )

    # Platform identification
    phone_e164 = Column(
        String(15), nullable=False, index=True, comment="Phone number in E.164 format"
    )
    platform = Column(
        String(20),
        nullable=False,
        index=True,
        comment="Platform being validated (instagram, whatsapp, etc.)",
    )

    # Validation results
    is_valid = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="True if number is valid on this platform",
    )
    is_business = Column(
        Boolean,
        nullable=True,
        default=False,
        comment="True if account is business/professional",
    )
    is_premium = Column(
        Boolean,
        nullable=True,
        default=False,
        comment="True if account has premium features",
    )
    confidence_score = Column(
        Numeric(3, 2),
        nullable=False,
        default=0.50,
        comment="Confidence in validation result (0.0-1.0)",
    )

    # Platform-specific data
    platform_details = Column(
        JSONB, nullable=True, default={}, comment="Platform-specific validation details"
    )
    profile_info = Column(
        JSONB, nullable=True, default={}, comment="Profile information if available"
    )

    # Validation metadata
    validation_method = Column(
        String(50), nullable=True, comment="Method used for validation"
    )
    response_time_ms = Column(
        Integer, nullable=True, comment="API response time in milliseconds"
    )
    validation_source = Column(
        String(100), nullable=True, comment="Source service used for validation"
    )
    user_agent_used = Column(
        String(200), nullable=True, comment="User agent string used"
    )
    proxy_used = Column(String(100), nullable=True, comment="Proxy used for validation")

    # Instagram-specific fields (for our current integration)
    instagram_status = Column(
        String(50), nullable=True, comment="Instagram API status response"
    )
    instagram_active = Column(
        Boolean, nullable=True, comment="Instagram-specific active status"
    )
    attempts = Column(
        Integer, nullable=False, default=0, comment="Number of validation attempts"
    )
    error_message = Column(
        Text, nullable=True, comment="Error message if validation failed"
    )

    # Cache and expiration
    validated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
        comment="When validation was performed",
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW() + INTERVAL '24 hours'"),
        comment="When validation expires",
    )

    # Constraints
    __table_args__ = (
        # Ensure unique validation per phone/platform
        CheckConstraint(
            "confidence_score >= 0.00 AND confidence_score <= 1.00",
            name="ck_confidence_range",
        ),
        CheckConstraint(
            "platform IN ('whatsapp', 'instagram', 'facebook', 'google', 'apple')",
            name="ck_platform_values",
        ),
        CheckConstraint("response_time_ms >= 0", name="ck_response_time_positive"),
        CheckConstraint("attempts >= 0", name="ck_attempts_positive"),
        # Unique constraint handled by migration
    )

    @property
    def is_expired(self) -> bool:
        """Check if validation has expired"""
        from datetime import datetime

        return self.expires_at < datetime.utcnow()

    @property
    def is_instagram_validation(self) -> bool:
        """Check if this is an Instagram validation"""
        return self.platform == PlatformType.INSTAGRAM.value

    @property
    def validation_age_hours(self) -> int:
        """Get age of validation in hours"""
        from datetime import datetime

        delta = datetime.utcnow() - self.validated_at
        return int(delta.total_seconds() / 3600)

    def update_instagram_result(
        self,
        instagram_active: bool,
        instagram_status: str,
        details: str,
        proxy_used: str,
        attempts: int,
        processing_time: Optional[float] = None,
        error_message: Optional[str] = None,
    ):
        """Update with Instagram validation results"""
        # Basic validation result
        self.is_valid = instagram_active
        self.instagram_active = instagram_active
        self.instagram_status = instagram_status

        # Metadata
        self.proxy_used = proxy_used
        self.attempts = attempts
        self.error_message = error_message

        # Calculate confidence based on Instagram response
        if instagram_status == "error" or error_message:
            self.confidence_score = 0.30  # Low confidence on errors
        elif "rate" in instagram_status.lower():
            self.confidence_score = 0.40  # Low confidence on rate limits
        elif instagram_active:
            self.confidence_score = 0.95  # High confidence for active
        else:
            self.confidence_score = 0.85  # Good confidence for inactive

        # Store detailed information
        self.platform_details = {
            "instagram_status": instagram_status,
            "details": details,
            "processing_time_ms": int(processing_time * 1000)
            if processing_time
            else None,
            "validation_timestamp": self.validated_at.isoformat(),
        }

        # Update response time
        if processing_time:
            self.response_time_ms = int(processing_time * 1000)

    def to_summary_dict(self) -> dict[str, Any]:
        """Get summary dictionary for API responses"""
        return {
            "platform": self.platform,
            "is_valid": self.is_valid,
            "is_business": self.is_business,
            "confidence_score": float(self.confidence_score)
            if self.confidence_score
            else 0.0,
            "validated_at": self.validated_at.isoformat()
            if self.validated_at
            else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "validation_age_hours": self.validation_age_hours,
            "is_expired": self.is_expired,
        }

    def __repr__(self):
        return (
            f"<PlatformValidation(contact_id={self.contact_id}, "
            f"platform={self.platform}, is_valid={self.is_valid})>"
        )
