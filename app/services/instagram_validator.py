"""
Instagram Validator Service - Real API Integration

This service integrates with the Instagram Validator API running on port 8004
to perform real phone number validation for Instagram platform.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class InstagramValidatorService:
    """Real Instagram Validator API integration service"""

    def __init__(self):
        # Use Docker service name for inter-container communication
        self.api_url = "http://sms_instagram_validator:8002"  # Internal Docker port
        self.api_key = "Nexgen2025apikey"
        self.timeout = 30.0

    async def health_check(self) -> Dict[str, Any]:
        """Check if Instagram Validator API is available"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.api_url}/health")
                response.raise_for_status()
                return {
                    "available": True,
                    "status": response.json(),
                    "response_time": response.elapsed.total_seconds(),
                }
        except Exception as e:
            logger.error(f"Instagram Validator API health check failed: {str(e)}")
            return {"available": False, "error": str(e), "response_time": None}

    async def validate_single_phone(self, phone_number: str) -> Dict[str, Any]:
        """Validate a single phone number"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                payload = {"number": phone_number}
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                }

                response = await client.post(
                    f"{self.api_url}/validate/single",
                    json=payload,
                    headers=headers,
                )

                response.raise_for_status()
                result = response.json()

                # Return raw Instagram API response for proper parsing
                return result

        except httpx.TimeoutException:
            logger.error(f"Timeout validating phone {phone_number}")
            return {
                "phone_number": phone_number,
                "is_valid": False,
                "error": "timeout",
                "validation_timestamp": datetime.utcnow().isoformat(),
            }
        except httpx.HTTPStatusError as e:
            logger.error(
                f"HTTP error validating phone {phone_number}: {e.response.status_code}"
            )
            return {
                "phone_number": phone_number,
                "is_valid": False,
                "error": f"http_error_{e.response.status_code}",
                "validation_timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            logger.error(f"Unexpected error validating phone {phone_number}: {str(e)}")
            return {
                "phone_number": phone_number,
                "is_valid": False,
                "error": "unexpected_error",
                "validation_timestamp": datetime.utcnow().isoformat(),
            }

    async def validate_batch_phones(
        self,
        phone_numbers: List[str],
        batch_size: int = 50,
        delay_between_batches: float = 1.0,
    ) -> Dict[str, Any]:
        """Validate multiple phone numbers in batches"""

        total_phones = len(phone_numbers)
        results = []
        successful_validations = 0
        failed_validations = 0

        logger.info(f"Starting batch validation of {total_phones} phone numbers")

        # Process in batches to avoid overwhelming the API
        for i in range(0, total_phones, batch_size):
            batch = phone_numbers[i : i + batch_size]
            batch_number = (i // batch_size) + 1
            total_batches = (total_phones + batch_size - 1) // batch_size

            logger.info(
                f"Processing batch {batch_number}/{total_batches} ({len(batch)} phones)"
            )

            # Process batch concurrently
            batch_tasks = [self.validate_single_phone(phone) for phone in batch]
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

            # Process results
            for result in batch_results:
                if isinstance(result, Exception):
                    logger.error(f"Exception in batch validation: {str(result)}")
                    failed_validations += 1
                    results.append(
                        {
                            "phone_number": "unknown",
                            "is_valid": False,
                            "error": "batch_exception",
                            "validation_timestamp": datetime.utcnow().isoformat(),
                        }
                    )
                else:
                    results.append(result)
                    if result.get("is_valid", False):
                        successful_validations += 1
                    else:
                        failed_validations += 1

            # Delay between batches to be respectful to the API
            if i + batch_size < total_phones:
                await asyncio.sleep(delay_between_batches)

        return {
            "total_processed": len(results),
            "successful_validations": successful_validations,
            "failed_validations": failed_validations,
            "success_rate": (successful_validations / len(results)) * 100
            if results
            else 0,
            "results": results,
            "processing_completed_at": datetime.utcnow().isoformat(),
        }

    async def get_api_stats(self) -> Dict[str, Any]:
        """Get Instagram Validator API statistics"""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.api_url}/stats")
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Error getting Instagram API stats: {str(e)}")
            return {"error": str(e)}


# Singleton instance
instagram_validator = InstagramValidatorService()
