-- Author: Lokmane AMARI
-- 05_world_schema.sql - v4: the WORLD layer of the database (the geography of science).
-- Run after 01_schema.sql; then 06_world_data.sql and 07_world_queries.sql.
--
-- COUNTRIES (1) --< COUNTRY_OUTPUT >-- year          papers of a country in a year
-- COUNTRIES (2) --< COUNTRY_COLLAB                   papers co-signed by two countries in a year
--                   (recursive N:M relationship of COUNTRIES with itself, stored once per pair:
--                    iso_a < iso_b, enforced by a CHECK)
-- COUNTRIES --< COUNTRY_FIELD_OUTPUT >-- RESEARCH_FIELDS   papers of a country in a field
-- WORLD_OUTPUT: papers of the whole world per year (denominator of every share).

CREATE TABLE COUNTRIES (
    iso2        CHAR(2)       PRIMARY KEY,
    name        VARCHAR2(100) NOT NULL,
    region      VARCHAR2(40)  NOT NULL,
    subregion   VARCHAR2(60),
    lat         NUMBER(6,2)   CHECK (lat BETWEEN -90 AND 90),
    lon         NUMBER(6,2)   CHECK (lon BETWEEN -180 AND 180),
    is_major    NUMBER(1)     DEFAULT 0 NOT NULL CHECK (is_major IN (0, 1))
);

CREATE TABLE RESEARCH_FIELDS (
    field_id    NUMBER(4)     PRIMARY KEY,
    name        VARCHAR2(100) NOT NULL UNIQUE
);

CREATE TABLE WORLD_OUTPUT (
    pub_year    NUMBER(4)     PRIMARY KEY CHECK (pub_year BETWEEN 1990 AND 2100),
    n_works        NUMBER(10) NOT NULL CHECK (n_works > 0),     -- all indexed works
    n_with_country NUMBER(10) NOT NULL,                          -- works with >= 1 known country
    CONSTRAINT ck_with_country CHECK (n_with_country BETWEEN 1 AND n_works)
);

CREATE TABLE COUNTRY_OUTPUT (
    iso2          CHAR(2)    NOT NULL REFERENCES COUNTRIES(iso2) ON DELETE CASCADE,
    pub_year      NUMBER(4)  NOT NULL REFERENCES WORLD_OUTPUT(pub_year),
    n_works       NUMBER(10) NOT NULL CHECK (n_works > 0),
    n_open_access NUMBER(10) DEFAULT 0 NOT NULL,
    CONSTRAINT pk_country_output PRIMARY KEY (iso2, pub_year),
    CONSTRAINT ck_oa_le_total CHECK (n_open_access BETWEEN 0 AND n_works)
);

CREATE TABLE COUNTRY_COLLAB (
    iso_a     CHAR(2)    NOT NULL REFERENCES COUNTRIES(iso2) ON DELETE CASCADE,
    iso_b     CHAR(2)    NOT NULL REFERENCES COUNTRIES(iso2) ON DELETE CASCADE,
    pub_year  NUMBER(4)  NOT NULL REFERENCES WORLD_OUTPUT(pub_year),
    n_works   NUMBER(10) NOT NULL CHECK (n_works > 0),
    CONSTRAINT pk_country_collab PRIMARY KEY (iso_a, iso_b, pub_year),
    CONSTRAINT ck_pair_order CHECK (iso_a < iso_b)
);

CREATE TABLE COUNTRY_FIELD_OUTPUT (
    iso2      CHAR(2)    NOT NULL REFERENCES COUNTRIES(iso2) ON DELETE CASCADE,
    field_id  NUMBER(4)  NOT NULL REFERENCES RESEARCH_FIELDS(field_id),
    pub_year  NUMBER(4)  NOT NULL REFERENCES WORLD_OUTPUT(pub_year),
    n_works   NUMBER(10) NOT NULL CHECK (n_works >= 0),
    CONSTRAINT pk_country_field PRIMARY KEY (iso2, field_id, pub_year)
);

CREATE INDEX ix_collab_b    ON COUNTRY_COLLAB(iso_b, pub_year);
CREATE INDEX ix_output_year ON COUNTRY_OUTPUT(pub_year);

-- Both directions of every partnership, so that "partners of X" is a single filter.
CREATE VIEW V_COLLAB_BOTH AS
SELECT iso_a AS iso, iso_b AS partner, pub_year, n_works FROM COUNTRY_COLLAB
UNION ALL
SELECT iso_b, iso_a, pub_year, n_works FROM COUNTRY_COLLAB;
