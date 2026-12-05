-- SYNTHETIC F-A test inputs, including all pub_ and asm_ rows.
-- These sample rows are independent of the real-world generator settings.

INSERT INTO syn_stores VALUES
    ('S01', 'Store 01', 3.145, 101.700, 'M', 'city centre', DATE '2023-01-02'),
    ('S02', 'Store 02', 3.218, 101.665, 'S', 'city centre', DATE '2023-01-02'),
    ('S03', 'Store 03', 3.133, 101.780, 'M', 'city centre', DATE '2023-01-02'),
    ('S04', 'Store 04', 3.075, 101.610, 'L', 'suburban', DATE '2023-01-02'),
    ('S05', 'Store 05', 3.060, 101.735, 'M', 'suburban', DATE '2023-01-02');

INSERT INTO pub_places
SELECT -row_number() OVER (ORDER BY store_id), 'mall', lat, lon
FROM syn_stores;

CREATE TEMP TABLE fixture_cells AS
SELECT store_id, store_id || '-' || lpad(cell_number::VARCHAR, 2, '0') AS cell_id,
       s.lat + (cell_number % 5 - 2) * 0.009 AS lat,
       s.lon + (cell_number // 5 - 0.5) * 0.009 AS lon,
       cell_number
FROM syn_stores s CROSS JOIN range(10) AS cells(cell_number);

INSERT INTO pub_cells
SELECT cell_id, lat, lon, 900 + cell_number * 70, 'Fixture district', 1.0
FROM fixture_cells;

INSERT INTO pub_calendar
SELECT monday::DATE, isoyear(monday), week(monday), [], [], false
FROM generate_series(DATE '2024-12-30', DATE '2026-10-26', INTERVAL '1 week') AS weeks(monday);

INSERT INTO asm_calendar
SELECT week_start, month(week_start) <> month(week_start + 7), NULL
FROM pub_calendar;

INSERT INTO syn_competitors VALUES
    ('C01', 'Rival A', 3.066, 101.737, '2026-W28');

-- Match the same ISO weeks year over year with small, repeatable weekly changes.
-- Store 01 shifts sales online. Store 05 steps down before Rival A opens.
INSERT INTO syn_sales
WITH weekly_sales AS (
    SELECT store_id, week_start, category,
           1000 + (right(store_id, 1)::INTEGER - 1) * 50 + category_offset
               + (iso_week % 5 - 2) * 10
               - CASE
                   WHEN store_id = 'S01' AND iso_year = 2026 AND iso_week >= 16 THEN 120
                   WHEN store_id = 'S05' AND iso_year = 2026 AND iso_week >= 16 THEN 140
                   ELSE 0
                 END AS amount
    FROM syn_stores CROSS JOIN pub_calendar
    CROSS JOIN (VALUES ('A', 100), ('B', 0)) AS categories(category, category_offset)
)
SELECT store_id, week_start, category, amount // 10, amount
FROM weekly_sales;

INSERT INTO syn_sales
SELECT * FROM syn_sales
WHERE store_id = 'S05' AND strftime(week_start, '%G-W%V') = '2026-W30';

INSERT INTO syn_online
WITH cell_sales AS (
    SELECT cell_id, week_start, 32 + cell_number * 2
           + CASE WHEN store_id = 'S01' AND iso_year = 2026 AND iso_week >= 16
                  THEN 24 ELSE 0 END AS amount
    FROM fixture_cells CROSS JOIN pub_calendar
)
SELECT cell_id, week_start, amount // 2, amount
FROM cell_sales;

INSERT INTO syn_stock
SELECT DISTINCT store_id, week_start, category, 0.3
FROM syn_sales;

INSERT INTO syn_reviews VALUES
    ('R01', 'S01', DATE '2026-08-03', 4, 'en', 'I order online now and collect less often.'),
    ('R02', 'S02', DATE '2026-08-04', 4, 'en', 'The staff helped me find what I wanted.'),
    ('R03', 'S03', DATE '2026-08-05', 3, 'ms', 'Tempat letak kereta agak penuh.'),
    ('R04', 'S04', DATE '2026-08-06', 3, 'en', 'The queue was longer than usual.'),
    ('R05', 'S05', DATE '2026-08-07', 3, 'en', 'Rival A opened nearby recently.');

COMMENT ON TABLE pub_places IS 'SYNTHETIC fixture mall points';
COMMENT ON TABLE pub_cells IS 'SYNTHETIC fixture cells and demographics';
COMMENT ON TABLE pub_calendar IS 'SYNTHETIC fixture calendar';
COMMENT ON TABLE asm_calendar IS 'SYNTHETIC fixture calendar assumptions';
COMMENT ON TABLE syn_stores IS 'SYNTHETIC fixture stores';
COMMENT ON TABLE syn_competitors IS 'SYNTHETIC fixture rival';
COMMENT ON TABLE syn_sales IS 'SYNTHETIC fixture sales';
COMMENT ON TABLE syn_online IS 'SYNTHETIC fixture online orders';
COMMENT ON TABLE syn_stock IS 'SYNTHETIC fixture stock';
COMMENT ON TABLE syn_reviews IS 'SYNTHETIC fixture reviews';
