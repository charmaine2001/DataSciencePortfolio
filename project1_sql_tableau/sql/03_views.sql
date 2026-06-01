-- =============================================================================
-- Project 1: COVID-19 SQL Data Exploration & Tableau Dashboard
-- File     : 03_views.sql
-- Purpose  : Reusable views for Tableau, ad-hoc analysis, and ML pipeline
-- Target   : MySQL 8.0+
-- Views    : v_death_rates, v_vaccination_progress, v_continental_burden
-- =============================================================================

USE covid_portfolio;

-- =============================================================================
-- View: v_death_rates
-- Daily death rate per country (country-level rows only)
-- Useful for: country drill-down, time-series mortality analysis
-- =============================================================================

DROP VIEW IF EXISTS v_death_rates;

CREATE VIEW v_death_rates AS
SELECT
    d.iso_code,
    d.continent,
    d.location,
    d.date,
    d.population,
    d.total_cases,
    d.new_cases,
    d.total_deaths,
    d.new_deaths,
    CASE
        WHEN d.total_cases > 0
        THEN ROUND(d.total_deaths / d.total_cases * 100, 6)
        ELSE NULL
    END                                                         AS death_rate,
    CASE
        WHEN d.population > 0
        THEN ROUND(d.total_cases / d.population * 100, 6)
        ELSE NULL
    END                                                         AS infection_rate
FROM covid_deaths d
WHERE d.continent IS NOT NULL;


-- =============================================================================
-- View: v_vaccination_progress
-- Rolling vaccination count and percentage of population vaccinated per country
-- Joins covid_deaths (population) with covid_vaccinations (vax figures)
-- Useful for: vaccination rollout charts, correlation with death rates
-- =============================================================================

DROP VIEW IF EXISTS v_vaccination_progress;

CREATE VIEW v_vaccination_progress AS
SELECT
    d.iso_code,
    d.continent,
    d.location,
    d.date,
    d.population,
    v.new_vaccinations,
    v.total_vaccinations,
    v.people_vaccinated,
    v.people_fully_vaccinated,
    CASE
        WHEN d.population > 0
        THEN ROUND(v.people_vaccinated / d.population * 100, 4)
        ELSE NULL
    END                                                         AS vax_rate,
    CASE
        WHEN d.population > 0
        THEN ROUND(v.people_fully_vaccinated / d.population * 100, 4)
        ELSE NULL
    END                                                         AS fully_vax_rate,
    SUM(v.new_vaccinations)
        OVER (PARTITION BY d.location ORDER BY d.date)          AS rolling_vaccinations
FROM covid_deaths d
INNER JOIN covid_vaccinations v
    ON d.location = v.location
    AND d.date    = v.date
WHERE d.continent IS NOT NULL;


-- =============================================================================
-- View: v_continental_burden
-- Continent-level aggregate: total cases, deaths, vaccinations, rates
-- Useful for: bar charts, regional comparison tables
-- =============================================================================

DROP VIEW IF EXISTS v_continental_burden;

CREATE VIEW v_continental_burden AS
SELECT
    d.location                                                   AS continent,
    MAX(d.date)                                                  AS latest_date,
    MAX(d.total_cases)                                           AS total_cases,
    MAX(d.total_deaths)                                          AS total_deaths,
    CASE
        WHEN MAX(d.total_cases) > 0
        THEN ROUND(MAX(d.total_deaths) / MAX(d.total_cases) * 100, 4)
        ELSE NULL
    END                                                          AS death_rate,
    MAX(v.total_vaccinations)                                    AS total_vaccinations,
    MAX(v.people_vaccinated)                                     AS people_vaccinated,
    MAX(v.people_fully_vaccinated)                               AS people_fully_vaccinated,
    MAX(d.population)                                            AS population,
    CASE
        WHEN MAX(d.population) > 0
        THEN ROUND(MAX(v.people_vaccinated) / MAX(d.population) * 100, 4)
        ELSE NULL
    END                                                          AS vax_rate
FROM covid_deaths d
LEFT JOIN covid_vaccinations v
    ON d.location = v.location
    AND d.date    = v.date
WHERE d.continent IS NULL
  AND d.location NOT IN ('World', 'European Union', 'International',
                         'High income', 'Upper middle income',
                         'Lower middle income', 'Low income')
GROUP BY d.location;
