#!/usr/bin/env python3
"""
Script para crear múltiples jobs de prueba
"""

import json
import time
from datetime import datetime

import requests

BASE_URL = "http://localhost:8000/api/v1/dashboard/validation-jobs"


def create_job(job_number: int, total_contacts: int = 1000):
    """Crear un job de prueba"""
    payload = {
        "name": f"Test Job {job_number} - {total_contacts} Contactos",
        "description": f"Prueba de rendimiento optimizado #{job_number}",
        "platforms": ["instagram"],
        "max_contacts": total_contacts,
        "filters": {
            "created_after": "2020-01-01T00:00:00",
            "created_before": "2025-12-31T23:59:59",
            "has_phone": True,
            "is_active": True,
        },
        "options": {
            "batch_size": 100,
            "process_duplicates": False,
            "auto_fix_phones": True,
            "skip_recently_validated": True,
            "recent_validation_days": 30,
        },
    }

    try:
        response = requests.post(BASE_URL, json=payload)
        if response.status_code == 200:
            data = response.json()
            job_id = data.get("job_uuid") or data.get("id")
            print(f"✅ Job {job_number} creado: {job_id}")
            return job_id
        else:
            print(f"❌ Error creando job {job_number}: {response.status_code}")
            print(response.text)
            return None
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return None


def main():
    """Crear 5 jobs de prueba"""
    print("🚀 Creando 5 jobs de prueba de 1000 contactos cada uno...")
    print(f"⏰ Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    job_ids = []
    for i in range(1, 6):
        job_id = create_job(i, 1000)
        if job_id:
            job_ids.append(job_id)
        # Pequeña pausa entre jobs
        if i < 5:
            time.sleep(2)

    print(f"\n📊 Resumen: {len(job_ids)}/5 jobs creados exitosamente")
    print(f"⏰ Fin: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if job_ids:
        print("\n📝 IDs de jobs creados:")
        for idx, job_id in enumerate(job_ids, 1):
            print(f"   {idx}. {job_id}")


if __name__ == "__main__":
    main()
