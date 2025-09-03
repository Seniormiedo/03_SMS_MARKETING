"""Update contacts table with platform validation fields

Revision ID: 006
Revises: 005
Create Date: 2025-08-24

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None

def batch_update_column(op, table_name, column_name, value, where_condition, batch_size=100000):
    """Update column in batches with progress tracking"""
    import time

    # Get total count first
    conn = op.get_bind()
    count_query = sa.text(f"SELECT COUNT(*) FROM {table_name} WHERE {where_condition}")
    result = conn.execute(count_query)
    total_count = result.scalar()

    if total_count == 0:
        print(f"✅ No hay registros para actualizar en {column_name}")
        return

    print(f"📊 Total de registros a actualizar: {total_count:,}")

    updated = 0
    batch_num = 0
    start_time = time.time()

    while updated < total_count:
        batch_num += 1
        batch_start = time.time()

        # Update batch
        update_query = sa.text(f"""
        UPDATE {table_name}
        SET {column_name} = {value}
        WHERE {where_condition}
        AND ctid IN (
            SELECT ctid FROM {table_name}
            WHERE {where_condition}
            LIMIT {batch_size}
        )
        """)

        result = conn.execute(update_query)
        batch_updated = result.rowcount
        updated += batch_updated

        batch_time = time.time() - batch_start
        total_time = time.time() - start_time

        if batch_updated > 0:
            progress_pct = (updated / total_count) * 100
            avg_time_per_batch = total_time / batch_num
            estimated_remaining = ((total_count - updated) / batch_size) * avg_time_per_batch

            print(f"🔄 Lote {batch_num}: {batch_updated:,} registros ({batch_time:.2f}s)")
            print(f"📈 Progreso: {updated:,}/{total_count:,} ({progress_pct:.1f}%) - ETA: {estimated_remaining:.0f}s")
        else:
            # No more records to update
            break

    total_time = time.time() - start_time
    print(f"✅ {column_name} actualizado: {updated:,} registros en {total_time:.2f} segundos")
    print(f"⚡ Velocidad promedio: {updated/total_time:.0f} registros/segundo")

def upgrade() -> None:
    print("🚀 INICIANDO MIGRACIÓN 006: Agregando campos de plataformas a tabla contacts")
    print("⚠️  Esta migración actualizará ~31M registros en lotes de 100k")
    print("📊 Progreso será mostrado en tiempo real...")

    # Add platform validation flags to existing contacts table
    print("📝 Agregando columnas de validación por plataforma...")
    op.add_column('contacts', sa.Column('whatsapp_validated', sa.Boolean(), nullable=True, default=None))
    op.add_column('contacts', sa.Column('instagram_validated', sa.Boolean(), nullable=True, default=None))
    op.add_column('contacts', sa.Column('facebook_validated', sa.Boolean(), nullable=True, default=None))
    op.add_column('contacts', sa.Column('google_validated', sa.Boolean(), nullable=True, default=None))
    op.add_column('contacts', sa.Column('apple_validated', sa.Boolean(), nullable=True, default=None))

    # Add validation metadata
    print("📝 Agregando columnas de metadata de validación...")
    op.add_column('contacts', sa.Column('last_platform_validation', sa.DateTime(timezone=True), nullable=True))
    op.add_column('contacts', sa.Column('platform_validation_count', sa.Integer(), nullable=True, default=0))

    # Update existing records in batches with progress tracking
    print("📊 Actualizando platform_validation_count en lotes...")
    batch_update_column(op, 'contacts', 'platform_validation_count', 0, 'platform_validation_count IS NULL')

    # Now make the column NOT NULL
    print("🔒 Haciendo platform_validation_count NOT NULL...")
    op.alter_column('contacts', 'platform_validation_count', nullable=False)

    # Add lead scoring fields
    print("📝 Agregando columnas de lead scoring...")
    op.add_column('contacts', sa.Column('lead_score', sa.Integer(), nullable=True))
    op.add_column('contacts', sa.Column('lead_tier', sa.String(length=20), nullable=True, default='UNKNOWN'))
    op.add_column('contacts', sa.Column('last_scored_at', sa.DateTime(timezone=True), nullable=True))

    # Update existing records in batches with progress tracking
    print("📊 Actualizando lead_tier en lotes...")
    batch_update_column(op, 'contacts', 'lead_tier', "'UNKNOWN'", 'lead_tier IS NULL')

    # Now make the column NOT NULL
    print("🔒 Haciendo lead_tier NOT NULL...")
    op.alter_column('contacts', 'lead_tier', nullable=False)

    # Add constraint for lead_tier values
    print("🛡️  Agregando constraints de validación...")
    op.create_check_constraint(
        'ck_contacts_lead_tier_values',
        'contacts',
        "lead_tier IN ('PREMIUM', 'HIGH', 'MEDIUM', 'LOW', 'POOR', 'UNKNOWN')"
    )

    # Add constraint for lead_score range
    op.create_check_constraint(
        'ck_contacts_lead_score_range',
        'contacts',
        'lead_score IS NULL OR (lead_score >= 0 AND lead_score <= 100)'
    )

    # Add constraint for platform_validation_count
    op.create_check_constraint(
        'ck_contacts_platform_validation_count',
        'contacts',
        'platform_validation_count >= 0'
    )

    # Create indexes for new platform validation fields
    print("🔍 Creando índices para campos de validación de plataforma...")
    op.create_index('idx_contacts_instagram_validated', 'contacts', ['instagram_validated'],
                    postgresql_where=sa.text('instagram_validated = TRUE'))
    op.create_index('idx_contacts_whatsapp_validated', 'contacts', ['whatsapp_validated'],
                    postgresql_where=sa.text('whatsapp_validated = TRUE'))
    op.create_index('idx_contacts_facebook_validated', 'contacts', ['facebook_validated'],
                    postgresql_where=sa.text('facebook_validated = TRUE'))
    op.create_index('idx_contacts_google_validated', 'contacts', ['google_validated'],
                    postgresql_where=sa.text('google_validated = TRUE'))
    op.create_index('idx_contacts_apple_validated', 'contacts', ['apple_validated'],
                    postgresql_where=sa.text('apple_validated = TRUE'))

    # Create indexes for lead scoring
    op.create_index('idx_contacts_lead_score', 'contacts', [sa.text('lead_score DESC')],
                    postgresql_where=sa.text('lead_score IS NOT NULL'))
    op.create_index('idx_contacts_lead_tier', 'contacts', ['lead_tier'])
    op.create_index('idx_contacts_high_value', 'contacts', ['lead_tier', 'lead_score'],
                    postgresql_where=sa.text("lead_tier IN ('PREMIUM', 'HIGH') AND lead_score >= 70"))

    # Create index for platform validation tracking
    op.create_index('idx_contacts_last_platform_validation', 'contacts', ['last_platform_validation'])
    op.create_index('idx_contacts_platform_validation_count', 'contacts', ['platform_validation_count'])

    # Create composite index for Instagram-specific queries
    op.create_index('idx_contacts_instagram_combo', 'contacts',
                    ['instagram_validated', 'status', 'is_mobile'],
                    postgresql_where=sa.text('opt_out_at IS NULL AND is_mobile = TRUE'))

    print("🎉 MIGRACIÓN 006 COMPLETADA EXITOSAMENTE!")
    print("✅ Tabla contacts expandida con campos de Fase 2")
    print("✅ Todos los registros actualizados en lotes")
    print("✅ Índices y constraints aplicados")

def downgrade() -> None:
    # Drop indexes first
    op.drop_index('idx_contacts_instagram_combo', table_name='contacts')
    op.drop_index('idx_contacts_platform_validation_count', table_name='contacts')
    op.drop_index('idx_contacts_last_platform_validation', table_name='contacts')
    op.drop_index('idx_contacts_high_value', table_name='contacts')
    op.drop_index('idx_contacts_lead_tier', table_name='contacts')
    op.drop_index('idx_contacts_lead_score', table_name='contacts')
    op.drop_index('idx_contacts_apple_validated', table_name='contacts')
    op.drop_index('idx_contacts_google_validated', table_name='contacts')
    op.drop_index('idx_contacts_facebook_validated', table_name='contacts')
    op.drop_index('idx_contacts_whatsapp_validated', table_name='contacts')
    op.drop_index('idx_contacts_instagram_validated', table_name='contacts')

    # Drop constraints
    op.drop_constraint('ck_contacts_platform_validation_count', 'contacts', type_='check')
    op.drop_constraint('ck_contacts_lead_score_range', 'contacts', type_='check')
    op.drop_constraint('ck_contacts_lead_tier_values', 'contacts', type_='check')

    # Drop columns
    op.drop_column('contacts', 'last_scored_at')
    op.drop_column('contacts', 'lead_tier')
    op.drop_column('contacts', 'lead_score')
    op.drop_column('contacts', 'platform_validation_count')
    op.drop_column('contacts', 'last_platform_validation')
    op.drop_column('contacts', 'apple_validated')
    op.drop_column('contacts', 'google_validated')
    op.drop_column('contacts', 'facebook_validated')
    op.drop_column('contacts', 'instagram_validated')
    op.drop_column('contacts', 'whatsapp_validated')
