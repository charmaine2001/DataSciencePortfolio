-- =============================================================================
-- Project 1: COVID-19 SQL Data Exploration & Tableau Dashboard
-- File     : 00_schema_setup.sql
-- Purpose  : Create database, tables, and indexes for the covid_portfolio schema
-- Target   : MySQL 8.0+
-- Data src : CovidDeaths.xlsx / CovidVaccinations.xlsx (Our World in Data)
--            Converted to CSV by the ETL pipeline (project2_etl_pipeline)
-- =============================================================================

CREATE DATABASE IF NOT EXISTS covid_portfolio
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE covid_portfolio;

-- =============================================================================
-- Table: covid_deaths
-- Granularity: one row per (location, date)
-- Includes derived column death_rate for convenience; ETL pipeline populates it
-- =============================================================================

DROP TABLE IF EXISTS covid_deaths;

CREATE TABLE covid_deaths (
    id                          INT              NOT NULL AUTO_INCREMENT,
    iso_code                    VARCHAR(10)      NULL,
    continent                   VARCHAR(50)      NULL,
    location                    VARCHAR(100)     NOT NULL,
    date                        DATE             NOT NULL,
    population                  BIGINT           NULL,
    total_cases                 DECIMAL(15, 2)   NULL,
    new_cases                   DECIMAL(15, 2)   NULL,
    new_cases_smoothed          DECIMAL(15, 4)   NULL,
    total_deaths                DECIMAL(15, 2)   NULL,
    new_deaths                  DECIMAL(15, 2)   NULL,
    new_deaths_smoothed         DECIMAL(15, 4)   NULL,
    total_cases_per_million     DECIMAL(15, 4)   NULL,
    new_cases_per_million       DECIMAL(15, 4)   NULL,
    total_deaths_per_million    DECIMAL(15, 4)   NULL,
    new_deaths_per_million      DECIMAL(15, 4)   NULL,
    reproduction_rate           DECIMAL(8, 4)    NULL,
    icu_patients                DECIMAL(15, 2)   NULL,
    icu_patients_per_million    DECIMAL(15, 4)   NULL,
    hosp_patients               DECIMAL(15, 2)   NULL,
    hosp_patients_per_million   DECIMAL(15, 4)   NULL,
    weekly_icu_admissions       DECIMAL(15, 2)   NULL,
    weekly_hosp_admissions      DECIMAL(15, 2)   NULL,
    total_tests                 DECIMAL(15, 2)   NULL,
    new_tests                   DECIMAL(15, 2)   NULL,
    total_tests_per_thousand    DECIMAL(15, 4)   NULL,
    new_tests_per_thousand      DECIMAL(15, 4)   NULL,
    positive_rate               DECIMAL(8, 4)    NULL,
    tests_per_case              DECIMAL(10, 2)   NULL,
    median_age                  DECIMAL(5, 2)    NULL,
    aged_65_older               DECIMAL(8, 4)    NULL,
    aged_70_older               DECIMAL(8, 4)    NULL,
    gdp_per_capita              DECIMAL(15, 2)   NULL,
    extreme_poverty             DECIMAL(8, 4)    NULL,
    cardiovasc_death_rate       DECIMAL(10, 4)   NULL,
    diabetes_prevalence         DECIMAL(8, 4)    NULL,
    female_smokers              DECIMAL(8, 4)    NULL,
    male_smokers                DECIMAL(8, 4)    NULL,
    handwashing_facilities      DECIMAL(8, 4)    NULL,
    hospital_beds_per_thousand  DECIMAL(8, 4)    NULL,
    life_expectancy             DECIMAL(5, 2)    NULL,
    human_development_index     DECIMAL(5, 4)    NULL,
    excess_mortality            DECIMAL(10, 4)   NULL,
    death_rate                  DECIMAL(10, 4)   NULL,

    PRIMARY KEY (id),
    INDEX idx_location_date     (location, date),
    INDEX idx_continent         (continent),
    INDEX idx_iso_code          (iso_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- Table: covid_vaccinations
-- Granularity: one row per (location, date)
-- Includes derived column vax_rate for convenience; ETL pipeline populates it
-- =============================================================================

DROP TABLE IF EXISTS covid_vaccinations;

CREATE TABLE covid_vaccinations (
    id                              INT              NOT NULL AUTO_INCREMENT,
    iso_code                        VARCHAR(10)      NULL,
    continent                       VARCHAR(50)      NULL,
    location                        VARCHAR(100)     NOT NULL,
    date                            DATE             NOT NULL,
    total_vaccinations              DECIMAL(20, 2)   NULL,
    people_vaccinated               DECIMAL(20, 2)   NULL,
    people_fully_vaccinated         DECIMAL(20, 2)   NULL,
    total_boosters                  DECIMAL(20, 2)   NULL,
    new_vaccinations                DECIMAL(15, 2)   NULL,
    new_vaccinations_smoothed       DECIMAL(15, 4)   NULL,
    total_vaccinations_per_hundred  DECIMAL(10, 4)   NULL,
    people_vaccinated_per_hundred   DECIMAL(10, 4)   NULL,
    people_fully_vaccinated_per_hundred DECIMAL(10, 4) NULL,
    total_boosters_per_hundred      DECIMAL(10, 4)   NULL,
    new_vaccinations_smoothed_per_million DECIMAL(15, 4) NULL,
    new_people_vaccinated_smoothed  DECIMAL(15, 4)   NULL,
    new_people_vaccinated_smoothed_per_hundred DECIMAL(10, 4) NULL,
    stringency_index                DECIMAL(5, 2)    NULL,
    population_density              DECIMAL(10, 4)   NULL,
    population                      BIGINT           NULL,
    vax_rate                        DECIMAL(10, 4)   NULL,

    PRIMARY KEY (id),
    INDEX idx_location_date         (location, date),
    INDEX idx_continent             (continent),
    INDEX idx_iso_code              (iso_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- LOADING DATA
-- =============================================================================
--
-- Option A (Recommended): Run the ETL pipeline
-- -----------------------------------------------
-- The Python ETL pipeline (project2_etl_pipeline/pipeline.py) reads the source
-- XLSX files, transforms them, and loads the data directly into MySQL using
-- SQLAlchemy + pandas.to_sql(). No manual CSV conversion is required.
--
-- From the portfolio/project2_etl_pipeline/ directory, run:
--
--   python pipeline.py \
--     --source-dir "../../PortfolioProjects" \
--     --db-url "mysql+pymysql://USER:PASSWORD@HOST:3306/covid_portfolio"
--
-- The pipeline will populate both covid_deaths and covid_vaccinations.
--
-- Option B: Manual LOAD DATA INFILE (if CSV files are available)
-- ---------------------------------------------------------------
-- If you have already exported the XLSX files to CSV, you can load them
-- directly. MySQL's LOAD DATA INFILE requires the file to be accessible by
-- the MySQL server process (or use LOCAL keyword for client-side files).
--
-- Steps:
--   1. Export CovidDeaths.xlsx  → covid_deaths.csv
--      Export CovidVaccinations.xlsx → covid_vaccinations.csv
--   2. Ensure the CSV uses UTF-8 encoding, comma-separated, with a header row.
--   3. Run the statements below (adjust the file path for your environment).
--
-- NOTE: The column order in the CSV must match the order listed in the
-- FIELDS / column list below, or map them explicitly.
-- =============================================================================

-- Load covid_deaths
-- LOAD DATA LOCAL INFILE '/absolute/path/to/covid_deaths.csv'
-- INTO TABLE covid_portfolio.covid_deaths
-- CHARACTER SET utf8mb4
-- FIELDS TERMINATED BY ','
--        OPTIONALLY ENCLOSED BY '"'
-- LINES  TERMINATED BY '\n'
-- IGNORE 1 ROWS
-- (iso_code, continent, location, @raw_date, population,
--  total_cases, new_cases, new_cases_smoothed,
--  total_deaths, new_deaths, new_deaths_smoothed,
--  total_cases_per_million, new_cases_per_million,
--  total_deaths_per_million, new_deaths_per_million,
--  reproduction_rate,
--  icu_patients, icu_patients_per_million,
--  hosp_patients, hosp_patients_per_million,
--  weekly_icu_admissions, weekly_hosp_admissions,
--  total_tests, new_tests,
--  total_tests_per_thousand, new_tests_per_thousand,
--  positive_rate, tests_per_case,
--  median_age, aged_65_older, aged_70_older,
--  gdp_per_capita, extreme_poverty,
--  cardiovasc_death_rate, diabetes_prevalence,
--  female_smokers, male_smokers,
--  handwashing_facilities, hospital_beds_per_thousand,
--  life_expectancy, human_development_index,
--  excess_mortality, death_rate)
-- SET date = STR_TO_DATE(@raw_date, '%Y-%m-%d');

-- Load covid_vaccinations
-- LOAD DATA LOCAL INFILE '/absolute/path/to/covid_vaccinations.csv'
-- INTO TABLE covid_portfolio.covid_vaccinations
-- CHARACTER SET utf8mb4
-- FIELDS TERMINATED BY ','
--        OPTIONALLY ENCLOSED BY '"'
-- LINES  TERMINATED BY '\n'
-- IGNORE 1 ROWS
-- (iso_code, continent, location, @raw_date, population,
--  total_vaccinations, people_vaccinated, people_fully_vaccinated,
--  total_boosters, new_vaccinations, new_vaccinations_smoothed,
--  total_vaccinations_per_hundred, people_vaccinated_per_hundred,
--  people_fully_vaccinated_per_hundred, total_boosters_per_hundred,
--  new_vaccinations_smoothed_per_million,
--  new_people_vaccinated_smoothed,
--  new_people_vaccinated_smoothed_per_hundred,
--  stringency_index, population_density, vax_rate)
-- SET date = STR_TO_DATE(@raw_date, '%Y-%m-%d');

-- =============================================================================
-- Quick verification queries (run after loading)
-- =============================================================================
-- SHOW TABLES IN covid_portfolio;
-- SELECT COUNT(*) AS deaths_rows        FROM covid_portfolio.covid_deaths;
-- SELECT COUNT(*) AS vaccinations_rows  FROM covid_portfolio.covid_vaccinations;
-- SELECT MIN(date), MAX(date)           FROM covid_portfolio.covid_deaths;
-- SELECT DISTINCT continent             FROM covid_portfolio.covid_deaths WHERE continent IS NOT NULL;
