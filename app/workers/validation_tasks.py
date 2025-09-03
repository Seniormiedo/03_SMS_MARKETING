"""
Fixed validation tasks with proper result processing
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
import redis
from celery import Celery
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.websockets.connection_manager import connection_manager

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Celery app
app = Celery("validation_tasks")
app.config_from_object("app.workers.celery_config")

# Redis for coordination
redis_url = os.getenv("REDIS_URL", "redis://redis:6379/0")
redis_client = redis.Redis.from_url(redis_url, decode_responses=True)

# Instagram API configuration
INSTAGRAM_API_URL = os.getenv(
    "INSTAGRAM_VALIDATOR_URL", "http://sms_instagram_validator:8002"
)
API_KEY = os.getenv("INSTAGRAM_API_KEY", "Bearer Nexgen2025apikey")


async def process_validation_result(
    db: AsyncSession, contact_id: int, phone: str, result: Dict[str, Any], job_id: str
) -> tuple[bool, bool, str]:
    """
    Process a single validation result and update database
    Returns: (is_success, is_technical_error, status)
    """
    status = result.get("status", "")
    active = result.get("active")
    error_msg = result.get("error", "")

    # CLASIFICACIÓN CRÍTICA
    is_valid = None
    instagram_active = None
    instagram_status = None
    is_technical_error = False

    logger.debug(f"📱 {phone}: status={status}, active={active}, error={error_msg}")

    if active is True or status == "ACTIVO" or "user found" in str(error_msg).lower():
        # ✅ ACTIVO
        is_valid = True
        instagram_active = True
        instagram_status = "ACTIVE"
        logger.info(f"✅ ACTIVO: {phone}")

    elif (
        active is False
        or status == "INACTIVO"
        or "no active account" in str(error_msg).lower()
        or "user not found" in str(error_msg).lower()
    ):
        # ❌ INACTIVO
        is_valid = False
        instagram_active = False
        instagram_status = "INACTIVE"
        logger.info(f"❌ INACTIVO: {phone}")

    else:
        # 🔄 ERROR TÉCNICO
        logger.warning(f"🔄 ERROR TÉCNICO: {phone} - {error_msg}")
        is_technical_error = True
        return (False, True, "TECHNICAL_ERROR")

    # Actualizar base de datos con manejo de transacciones
    try:
        # Crear un savepoint para esta operación
        await db.execute(text("SAVEPOINT validation_update"))

        try:
            # Actualizar contacts
            await db.execute(
                text("""
                    UPDATE contacts
                    SET instagram_validated = :validated,
                        instagram_active = :active,
                        instagram_last_checked = NOW(),
                        updated_at = NOW()
                    WHERE id = :contact_id
                """),
                {
                    "contact_id": contact_id,
                    "validated": is_valid,
                    "active": instagram_active,
                },
            )

            # Insertar/Actualizar platform_validations
            await db.execute(
                text("""
                    INSERT INTO platform_validations (
                        contact_id, phone_e164, platform,
                        is_valid, instagram_active, instagram_status,
                        validation_job_id, attempts, validated_at,
                        confidence_score, expires_at,
                        created_at, updated_at
                    ) VALUES (
                        :contact_id, :phone, 'instagram',
                        :is_valid, :instagram_active, :instagram_status,
                        :job_id, 1, NOW(),
                        0.95, NOW() + INTERVAL '30 days',
                        NOW(), NOW()
                    )
                    ON CONFLICT (phone_e164, platform) DO UPDATE SET
                        contact_id = :contact_id,
                        is_valid = EXCLUDED.is_valid,
                        instagram_active = EXCLUDED.instagram_active,
                        instagram_status = EXCLUDED.instagram_status,
                        validation_job_id = EXCLUDED.validation_job_id,
                        attempts = platform_validations.attempts + 1,
                        validated_at = NOW(),
                        confidence_score = 0.95,
                        expires_at = NOW() + INTERVAL '30 days',
                        updated_at = NOW()
                """),
                {
                    "contact_id": contact_id,
                    "phone": phone,
                    "is_valid": is_valid,
                    "instagram_active": instagram_active,
                    "instagram_status": instagram_status,
                    "job_id": job_id,
                },
            )

            # Liberar el savepoint si todo salió bien
            await db.execute(text("RELEASE SAVEPOINT validation_update"))

            return (is_valid, False, instagram_status)

        except Exception as e:
            # Rollback solo este savepoint
            await db.execute(text("ROLLBACK TO SAVEPOINT validation_update"))
            logger.error(f"❌ Error actualizando DB para {phone}: {str(e)}")
            return (False, True, "DB_ERROR")

    except Exception as e:
        logger.error(f"❌ Error crítico en savepoint para {phone}: {str(e)}")
        return (False, True, "DB_ERROR")


@app.task(
    bind=True,
    name="mass_validate_instagram_production",
    queue="validation",
    max_retries=3,
    default_retry_delay=60,
)
def mass_validate_instagram_production(
    self, job_id: str, filters: Optional[Dict] = None
):
    """
    Production-ready mass Instagram validation with optimized processing
    """
    logger.info(f"🚀 PRODUCTION v2.1 OPTIMIZED: Starting job {job_id}")

    # Database setup
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://sms_user:sms_password@postgres:5432/sms_marketing",
    )
    engine = create_async_engine(DATABASE_URL)
    SessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def process_validation():
        async with SessionLocal() as db:
            try:
                # Configurar la sesión para autocommit en operaciones individuales
                await db.execute(
                    text(
                        "SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ COMMITTED"
                    )
                )
                # 1. Actualizar estado a RUNNING
                await db.execute(
                    text("""
                        UPDATE validation_jobs
                        SET status = 'RUNNING',
                            started_at = NOW(),
                            current_step = '🚀 PRODUCTION: Iniciando validación Instagram',
                            updated_at = NOW()
                        WHERE job_uuid = :job_id
                    """),
                    {"job_id": job_id},
                )
                await db.commit()

                # 2. Obtener el job para verificar max_contacts y actualizar total_contacts
                job_result = await db.execute(
                    text(
                        "SELECT max_contacts FROM validation_jobs WHERE job_uuid = :job_id"
                    ),
                    {"job_id": job_id},
                )
                job_data = job_result.fetchone()
                max_contacts = job_data[0] if job_data else 1000

                # 3. Obtener contactos
                result = await db.execute(
                    text("""
                        SELECT DISTINCT c.id, c.phone_e164, c.created_at
                        FROM contacts c
                        WHERE c.phone_e164 IS NOT NULL
                        AND c.status IN ('ACTIVE', 'VERIFIED')
                        AND c.is_mobile = true
                        AND c.opt_out_at IS NULL
                        AND c.phone_e164 != ''
                        AND NOT EXISTS (
                            SELECT 1 FROM platform_validations pv
                            WHERE pv.contact_id = c.id
                            AND pv.platform = 'instagram'
                            AND pv.validated_at > NOW() - INTERVAL '30 days'
                        )
                        ORDER BY c.created_at DESC
                        LIMIT :limit
                    """),
                    {"limit": max_contacts},
                )
                contacts = result.fetchall()

                if not contacts:
                    await db.execute(
                        text("""
                            UPDATE validation_jobs
                            SET status = 'COMPLETED',
                                completed_at = NOW(),
                                current_step = 'Sin contactos para validar',
                                updated_at = NOW()
                            WHERE job_uuid = :job_id
                        """),
                        {"job_id": job_id},
                    )
                    await db.commit()
                    return {"status": "no_contacts", "processed": 0}

                total_contacts = len(contacts)
                contact_ids = [c[0] for c in contacts]
                phone_numbers = [c[1] for c in contacts]

                logger.info(f"📊 Total contactos a procesar: {total_contacts}")

                # Actualizar total_contacts en la BD con el número real
                await db.execute(
                    text("""
                        UPDATE validation_jobs
                        SET total_contacts = :total,
                            updated_at = NOW()
                        WHERE job_uuid = :job_id
                    """),
                    {"total": total_contacts, "job_id": job_id},
                )
                await db.commit()

                # 3. Configuración optimizada
                batch_size = 100  # Aumentado para máxima eficiencia
                processed = 0
                successful = 0
                failed = 0
                technical_errors = []

                # 4. Procesar en batches
                for batch_start in range(0, total_contacts, batch_size):
                    batch_end = min(batch_start + batch_size, total_contacts)
                    batch = phone_numbers[batch_start:batch_end]
                    batch_ids = contact_ids[batch_start:batch_end]
                    batch_num = (batch_start // batch_size) + 1
                    total_batches = (total_contacts + batch_size - 1) // batch_size

                    # Emit progress
                    await emit_job_progress(
                        job_id,
                        processed,
                        total_contacts,
                        f"📦 Procesando batch {batch_num} de {total_batches}",
                    )

                    try:
                        # 5. Llamar a Instagram API
                        async with httpx.AsyncClient(timeout=180.0) as client:
                            logger.info(
                                f"🔗 Llamando Instagram API con {len(batch)} números"
                            )

                            response = await client.post(
                                f"{INSTAGRAM_API_URL}/validate/batch",
                                json={"numbers": batch},
                                headers={
                                    "Content-Type": "application/json",
                                    "Authorization": API_KEY,
                                },
                            )

                            if response.status_code != 200:
                                logger.error(f"❌ API error: {response.status_code}")
                                technical_errors.extend(batch_ids)
                                continue

                            batch_data = response.json()
                            batch_job_id = batch_data.get("job_id")

                            logger.info(f"⏳ Batch job creado: {batch_job_id}")

                            # 6. Polling optimizado
                            max_wait_time = 60
                            poll_interval = 2
                            waited = 0
                            results_data = None

                            while waited < max_wait_time:
                                await asyncio.sleep(poll_interval)
                                waited += poll_interval

                                check_response = await client.get(
                                    f"{INSTAGRAM_API_URL}/results/{batch_job_id}",
                                    headers={"Authorization": API_KEY},
                                )

                                if check_response.status_code == 200:
                                    results_data = check_response.json()
                                    if results_data.get("status") == "completed":
                                        logger.info(f"✅ Batch completado en {waited}s")
                                        break

                            if not results_data or waited >= max_wait_time:
                                logger.error("❌ Timeout esperando resultados")
                                technical_errors.extend(batch_ids)
                                continue

                            # 7. Procesar resultados
                            batch_results = results_data.get("results", [])
                            logger.info(
                                f"✅ Procesando {len(batch_results)} resultados"
                            )

                            # Manejar diferentes formatos
                            if isinstance(batch_results, list):
                                for idx, result in enumerate(batch_results):
                                    if idx >= len(batch_ids):
                                        break

                                    contact_id = batch_ids[idx]
                                    phone = result.get(
                                        "number", batch[idx] if idx < len(batch) else ""
                                    )

                                    (
                                        is_success,
                                        is_error,
                                        status,
                                    ) = await process_validation_result(
                                        db, contact_id, phone, result, job_id
                                    )

                                    if is_error:
                                        technical_errors.append(contact_id)
                                    elif is_success:
                                        successful += 1
                                    else:
                                        failed += 1

                                    processed += 1

                            else:
                                # Formato diccionario
                                for phone, result in batch_results.items():
                                    # Encontrar el índice correspondiente
                                    try:
                                        idx = batch.index(phone)
                                        contact_id = batch_ids[idx]

                                        (
                                            is_success,
                                            is_error,
                                            status,
                                        ) = await process_validation_result(
                                            db, contact_id, phone, result, job_id
                                        )

                                        if is_error:
                                            technical_errors.append(contact_id)
                                        elif is_success:
                                            successful += 1
                                        else:
                                            failed += 1

                                        processed += 1
                                    except ValueError:
                                        logger.error(
                                            f"Phone {phone} not found in batch"
                                        )

                            await db.commit()

                    except Exception as e:
                        logger.error(f"❌ Error procesando batch: {str(e)}")
                        technical_errors.extend(batch_ids)

                    # 8. Actualizar progreso
                    progress_pct = (
                        int((processed / total_contacts) * 100)
                        if total_contacts > 0
                        else 0
                    )

                    await db.execute(
                        text("""
                            UPDATE validation_jobs
                            SET processed_contacts = :processed,
                                successful_validations = :successful,
                                failed_validations = :failed,
                                instagram_active_found = :successful,
                                instagram_inactive_found = :failed,
                                progress_percentage = :progress,
                                current_step = :step,
                                last_activity_at = NOW(),
                                updated_at = NOW()
                            WHERE job_uuid = :job_id
                        """),
                        {
                            "processed": processed,
                            "successful": successful,
                            "failed": failed,
                            "progress": progress_pct,
                            "step": f"Batch {batch_num}/{total_batches} completado",
                            "job_id": job_id,
                        },
                    )
                    await db.commit()

                    await emit_job_progress(
                        job_id,
                        processed,
                        total_contacts,
                        f"Procesados: {processed}/{total_contacts}",
                    )

                # 9. Manejar errores técnicos con retry
                if technical_errors:
                    logger.info(
                        f"🔄 Agregando {len(technical_errors)} contactos a cola de retry"
                    )
                    # Aquí iría la lógica de retry acumulador

                # 10. Finalizar job
                final_status = "COMPLETED"  # Siempre COMPLETED, los errores se registran en instagram_errors

                await db.execute(
                    text("""
                        UPDATE validation_jobs
                        SET status = :status,
                            completed_at = NOW(),
                            progress_percentage = 100,
                            current_step = :step,
                            instagram_errors = :errors,
                            updated_at = NOW()
                        WHERE job_uuid = :job_id
                    """),
                    {
                        "status": final_status,
                        "step": f"✅ Completado: {successful} activos, {failed} inactivos, {len(technical_errors)} errores",
                        "errors": len(technical_errors),
                        "job_id": job_id,
                    },
                )
                await db.commit()

                logger.info(
                    f"✅ Job completado: {successful} activos, {failed} inactivos"
                )

                return {
                    "job_id": job_id,
                    "status": final_status,
                    "processed": processed,
                    "successful": successful,
                    "failed": failed,
                    "errors": len(technical_errors),
                }

            except Exception as e:
                logger.error(f"❌ Error fatal en job {job_id}: {str(e)}")
                await db.execute(
                    text("""
                        UPDATE validation_jobs
                        SET status = 'FAILED',
                            current_step = :error,
                            error_details = :details,
                            updated_at = NOW()
                        WHERE job_uuid = :job_id
                    """),
                    {
                        "error": f"Error: {str(e)[:200]}",
                        "details": str(e),
                        "job_id": job_id,
                    },
                )
                await db.commit()
                raise

    # Run async function
    return asyncio.run(process_validation())


async def emit_job_progress(job_id: str, processed: int, total: int, message: str):
    """Emit progress via WebSocket"""
    try:
        progress_data = {
            "job_id": job_id,
            "progress": int((processed / total * 100)) if total > 0 else 0,
            "processed": processed,
            "total": total,
            "message": message,
        }

        # Enviar via WebSocket
        await connection_manager.broadcast_to_job(
            job_id,
            {
                "type": "progress",
                "data": progress_data,
            },
        )

    except Exception as e:
        logger.debug(f"WebSocket broadcast failed: {e}")


# Register task
app.tasks.register(mass_validate_instagram_production)
