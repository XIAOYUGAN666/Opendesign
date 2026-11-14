"""Keep sealed generation manifests in their authoritative index rows."""

from alembic import op

revision = "19c739e21a48"
down_revision = "f4c2a8d906e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION pg_temp.compact_knowledge_generation_receipts(checkpoint jsonb)
        RETURNS jsonb LANGUAGE sql STABLE AS $$
        SELECT checkpoint
          || CASE WHEN jsonb_typeof(checkpoint->'generation_reservation') = 'object'
               THEN jsonb_build_object(
                 'generation_reservation',
                 (checkpoint->'generation_reservation') - array['asset_refs', 'ready_manifest']
                   || jsonb_build_object('ready_manifest_sha256', (
                     SELECT g.manifest_sha256 FROM knowledge_index_generations g
                     WHERE g.id::text = (checkpoint->'generation_reservation'->>'generation_id')
                       AND g.manifest_json = (checkpoint->'generation_reservation'->'ready_manifest')
                   ))
               )
               ELSE '{}'::jsonb END
          || CASE WHEN jsonb_typeof(checkpoint->'generation_history') = 'array'
               THEN jsonb_build_object('generation_history', (
                 SELECT coalesce(jsonb_agg(
                   value - array['asset_refs', 'ready_manifest']
                     || jsonb_build_object('ready_manifest_sha256', NULL)
                   ORDER BY ordinality
                 ), '[]'::jsonb)
                 FROM jsonb_array_elements(checkpoint->'generation_history') WITH ORDINALITY
               ))
               ELSE '{}'::jsonb END
        $$
        """
    )
    op.execute(
        """
        UPDATE knowledge_ingestion_jobs
        SET checkpoint_json = pg_temp.compact_knowledge_generation_receipts(checkpoint_json)
        WHERE checkpoint_json ?| array['generation_reservation', 'generation_history']
        """
    )
    op.execute(
        """
        UPDATE knowledge_mutations
        SET result_json = jsonb_set(result_json, '{checkpoint}',
            pg_temp.compact_knowledge_generation_receipts(result_json->'checkpoint'))
        WHERE (result_json->'checkpoint') ?| array['generation_reservation', 'generation_history']
        """
    )


def downgrade() -> None:
    raise RuntimeError(
        "Compact knowledge generation receipts require the document revision runtime"
    )
