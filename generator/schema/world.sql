-- DuckDB world schema. See docs/data-dictionary.md for grain and semantics.

CREATE TABLE pub_places (
    osm_id BIGINT PRIMARY KEY,
    kind VARCHAR NOT NULL CHECK (kind IN ('mall', 'retail')),
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL
);

CREATE TABLE pub_cells (
    cell_id VARCHAR PRIMARY KEY,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    population DOUBLE NOT NULL CHECK (population >= 0),
    district VARCHAR NOT NULL,
    income_index DOUBLE NOT NULL CHECK (income_index > 0)
);

CREATE TABLE pub_calendar (
    week_start DATE PRIMARY KEY,
    iso_year SMALLINT NOT NULL,
    iso_week SMALLINT NOT NULL,
    holidays VARCHAR[] NOT NULL,
    holiday_dates DATE[] NOT NULL,
    school_holiday BOOLEAN NOT NULL
);

CREATE TABLE asm_calendar (
    week_start DATE PRIMARY KEY,
    payday_in_week BOOLEAN NOT NULL,
    mega_sale VARCHAR
);

CREATE TABLE syn_stores (
    store_id VARCHAR PRIMARY KEY,
    name VARCHAR NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    size_band VARCHAR NOT NULL CHECK (size_band IN ('S', 'M', 'L')),
    area_type VARCHAR NOT NULL CHECK (area_type IN ('city centre', 'suburban')),
    opened DATE NOT NULL
);

CREATE TABLE syn_competitors (
    competitor_id VARCHAR PRIMARY KEY,
    name VARCHAR NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    open_week VARCHAR NOT NULL
);

-- Exact duplicate sales rows must load for data_check to find them.
CREATE TABLE syn_sales (
    store_id VARCHAR NOT NULL,
    week_start DATE NOT NULL,
    category VARCHAR NOT NULL,
    units BIGINT NOT NULL,
    value_rm DOUBLE NOT NULL
);

CREATE TABLE syn_online (
    cell_id VARCHAR NOT NULL,
    week_start DATE NOT NULL,
    orders BIGINT NOT NULL,
    value_rm DOUBLE NOT NULL,
    PRIMARY KEY (cell_id, week_start)
);

CREATE TABLE syn_stock (
    store_id VARCHAR NOT NULL,
    week_start DATE NOT NULL,
    category VARCHAR NOT NULL,
    out_of_stock_days DOUBLE NOT NULL CHECK (out_of_stock_days BETWEEN 0 AND 7),
    PRIMARY KEY (store_id, week_start, category)
);

CREATE TABLE syn_reviews (
    review_id VARCHAR PRIMARY KEY,
    store_id VARCHAR NOT NULL,
    review_date DATE NOT NULL,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    language VARCHAR NOT NULL CHECK (language IN ('en', 'ms')),
    text VARCHAR NOT NULL
);
