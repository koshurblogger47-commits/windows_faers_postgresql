-- FAERS ASCII QDE schema for the 2015 Q1+ workflow.
-- Source fields are VARCHAR to preserve FDA text values.
-- This file does not drop or overwrite existing tables.

CREATE TABLE IF NOT EXISTS demo (
    primaryid VARCHAR, caseid VARCHAR, caseversion VARCHAR,
    i_f_code VARCHAR, event_dt VARCHAR, mfr_dt VARCHAR,
    init_fda_dt VARCHAR, fda_dt VARCHAR, rept_cod VARCHAR,
    auth_num VARCHAR, mfr_num VARCHAR, mfr_sndr VARCHAR,
    lit_ref VARCHAR, age VARCHAR, age_cod VARCHAR, age_grp VARCHAR,
    sex VARCHAR, e_sub VARCHAR, wt VARCHAR, wt_cod VARCHAR,
    rept_dt VARCHAR, to_mfr VARCHAR, occp_cod VARCHAR,
    reporter_country VARCHAR, occr_country VARCHAR,
    source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS drug (
    primaryid VARCHAR, caseid VARCHAR, drug_seq VARCHAR,
    role_cod VARCHAR, drugname VARCHAR, prod_ai VARCHAR,
    val_vbm VARCHAR, route VARCHAR, dose_vbm VARCHAR,
    cum_dose_chr VARCHAR, cum_dose_unit VARCHAR, dechal VARCHAR,
    rechal VARCHAR, lot_num VARCHAR, exp_dt VARCHAR,
    nda_num VARCHAR, dose_amt VARCHAR, dose_unit VARCHAR,
    dose_form VARCHAR, dose_freq VARCHAR,
    source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS indi (
    primaryid VARCHAR, caseid VARCHAR, indi_drug_seq VARCHAR,
    indi_pt VARCHAR, source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS outc (
    primaryid VARCHAR, caseid VARCHAR, outc_cod VARCHAR,
    source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS reac (
    primaryid VARCHAR, caseid VARCHAR, pt VARCHAR,
    drug_rec_act VARCHAR, source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS rpsr (
    primaryid VARCHAR, caseid VARCHAR, rpsr_cod VARCHAR,
    source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS ther (
    primaryid VARCHAR, caseid VARCHAR, dsg_drug_seq VARCHAR,
    start_dt VARCHAR, end_dt VARCHAR, dur VARCHAR, dur_cod VARCHAR,
    source_year SMALLINT, source_quarter SMALLINT
);

CREATE TABLE IF NOT EXISTS faers_deleted_reports (
    caseid VARCHAR NOT NULL,
    deletion_year SMALLINT NOT NULL CHECK (deletion_year >= 2015),
    deletion_quarter SMALLINT NOT NULL CHECK (deletion_quarter BETWEEN 1 AND 4),
    source_file VARCHAR NOT NULL,
    PRIMARY KEY (caseid, deletion_year, deletion_quarter, source_file)
);

CREATE TABLE IF NOT EXISTS faers_imported_quarters (
    import_year SMALLINT NOT NULL CHECK (import_year >= 2015),
    import_quarter SMALLINT NOT NULL CHECK (import_quarter BETWEEN 1 AND 4),
    archive_name VARCHAR NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    demo_rows BIGINT,
    drug_rows BIGINT,
    indi_rows BIGINT,
    outc_rows BIGINT,
    reac_rows BIGINT,
    rpsr_rows BIGINT,
    ther_rows BIGINT,
    PRIMARY KEY (import_year, import_quarter)
);

-- Add provenance columns to an existing seven-table schema if they are absent.
ALTER TABLE demo ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE demo ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
ALTER TABLE drug ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE drug ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
ALTER TABLE indi ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE indi ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
ALTER TABLE outc ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE outc ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
ALTER TABLE reac ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE reac ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
ALTER TABLE rpsr ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE rpsr ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
ALTER TABLE ther ADD COLUMN IF NOT EXISTS source_year SMALLINT;
ALTER TABLE ther ADD COLUMN IF NOT EXISTS source_quarter SMALLINT;
