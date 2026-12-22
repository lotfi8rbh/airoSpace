-- SYNTHETIC DATA - generated for demo.
-- Data-quality checks. Every problem record becomes one row of dq_report.
CREATE OR REPLACE TABLE dq_report AS
SELECT 'missing_timestamp' AS check_name, event_id AS record_id,
       'start_time or end_time is empty' AS detail
FROM stg_operation_events
WHERE start_time IS NULL OR end_time IS NULL
UNION ALL
SELECT 'negative_duration', event_id, 'end_time is before start_time'
FROM stg_operation_events
WHERE end_time < start_time
UNION ALL
SELECT 'orphan_event', e.event_id, 'order ' || e.order_id || ' does not exist in ERP'
FROM stg_operation_events e
LEFT JOIN stg_production_orders o ON o.order_id = e.order_id
WHERE o.order_id IS NULL
UNION ALL
-- Reconciliation: units reported by the MES event must equal units inspected.
SELECT 'qty_mismatch', f.event_id,
       'event reports ' || f.total_qty || ' units, inspections show ' || COALESCE(q.units, 0)
FROM fact_operations f
LEFT JOIN (SELECT order_id, work_center_id, count(*) AS units
           FROM fact_inspections GROUP BY ALL) q
       ON q.order_id = f.order_id AND q.work_center_id = f.work_center_id
WHERE f.total_qty <> COALESCE(q.units, 0);
