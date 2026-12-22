-- SYNTHETIC DATA - generated for demo.
-- Star schema: two fact tables (what happened) surrounded by dimension tables (who/what/when).
-- ERP says what SHOULD be made (orders, routing); MES says what DID happen (events).
-- The join key is (order_id, work_center_id); the routing gives the standard time.

CREATE OR REPLACE TABLE dim_work_centre AS SELECT * FROM stg_work_centres;

CREATE OR REPLACE TABLE dim_part AS
SELECT part_number, set_type, qty_per_set FROM stg_bill_of_materials;

CREATE OR REPLACE TABLE dim_date AS
SELECT CAST(d AS DATE) AS date_key,
       CAST(date_trunc('week', d) AS DATE) AS week_start,
       month(d) AS month, year(d) AS year, isodow(d) <= 5 AS is_working_day
FROM range(DATE '2026-05-25', DATE '2027-03-22', INTERVAL 1 DAY) AS t(d);

-- One row per MES operation event that matches an ERP order.
CREATE OR REPLACE TABLE fact_operations AS
WITH joined AS (
    SELECT e.event_id, e.order_id, e.work_center_id, o.part_number, r.op_seq,
           e.start_time, e.end_time, o.release_date,
           e.good_qty, e.rework_qty, e.scrap_qty,
           e.good_qty + e.rework_qty + e.scrap_qty AS total_qty,
           e.duration_h,
           e.downtime_minutes / 60.0 AS downtime_h,
           NULLIF(e.downtime_reason, '') AS downtime_reason,
           r.std_hours_per_unit,
           lag(e.end_time) OVER (PARTITION BY e.order_id ORDER BY r.op_seq) AS previous_end,
           lag(r.op_seq)   OVER (PARTITION BY e.order_id ORDER BY r.op_seq) AS previous_seq
    FROM stg_operation_events e
    JOIN stg_production_orders o ON o.order_id = e.order_id          -- drops orphan events
    JOIN stg_routing r ON r.part_number = o.part_number
                      AND r.work_center_id = e.work_center_id
)
SELECT * EXCLUDE (previous_end, previous_seq),
       CAST(COALESCE(start_time, end_time) AS DATE) AS date_key,
       std_hours_per_unit * total_qty AS ideal_h,
       -- queue time = clock hours spent waiting since the previous step (or since release)
       date_diff('second',
                 CASE WHEN op_seq = 1 THEN release_date
                      WHEN previous_seq = op_seq - 1 THEN previous_end END,
                 start_time) / 3600.0 AS queue_h,
       -- only rows with both timestamps in the right order are used for time-based KPIs
       COALESCE(duration_h > 0 AND end_time > start_time, FALSE) AS is_valid
FROM joined;

CREATE OR REPLACE TABLE fact_inspections AS
SELECT i.*, o.part_number, CAST(i.inspected_at AS DATE) AS date_key
FROM stg_quality_inspections i
JOIN stg_production_orders o USING (order_id);
