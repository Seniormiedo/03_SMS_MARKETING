# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2025-01-02

### Added
- ✨ Instagram validation batch processing system with support for millions of contacts
- ✨ Real-time progress tracking via WebSocket for validation jobs
- ✨ Database column `instagram_active` to track Instagram account status
- ✨ Robust error handling with transaction savepoints
- ✨ Automatic retry mechanism for technical errors
- ✨ Job progress persistence and recovery

### Changed
- 🔄 Refactored `mass_validate_instagram_production` task for better performance and reliability
- 🔄 Updated validation logic to use batch API instead of single calls
- 🔄 Improved database transaction handling to prevent rollbacks on errors
- 🔄 Enhanced job status tracking with detailed statistics
- 🔄 Modified worker configuration to support dynamic queue assignment

### Fixed
- 🐛 Fixed `is_active` column reference error in worker queries
- 🐛 Fixed job status field length limitation (VARCHAR(20))
- 🐛 Fixed ON CONFLICT clause to use correct unique constraint
- 🐛 Fixed missing `confidence_score` and `expires_at` in platform_validations inserts
- 🐛 Fixed worker queue configuration in Docker setup
- 🐛 Fixed transaction isolation issues causing database errors
- 🐛 Fixed job progress counting duplicating processed contacts

### Database Changes
- Added `instagram_active` column to `contacts` table
- Updated `platform_validations` to include all required NOT NULL fields

### Performance Improvements
- 🚀 Batch processing of 100 contacts at a time
- 🚀 Parallel processing with multiple workers
- 🚀 Optimized database queries with proper indexing
- 🚀 Reduced WebSocket noise by changing warnings to debug level

### Infrastructure
- 🔧 Updated Dockerfile.worker to support dynamic queue configuration
- 🔧 Added CELERY_QUEUES environment variable support
- 🔧 Improved worker restart handling for code changes

## [1.1.0] - Previous Version

### Added
- Initial Instagram validation system
- Basic job processing
- Frontend dashboard
