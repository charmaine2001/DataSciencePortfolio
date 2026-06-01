-- =============================================================================
-- Project 1: COVID-19 SQL Data Exploration & Tableau Dashboard
-- File     : 02_tableau_export_queries.sql
-- Purpose  : The 4 primary queries that feed the Tableau dashboard
--            Ported from SQL Server to MySQL 8.0+
-- Target   : MySQL 8.0+
-- Run      : Execute against covid_portfolio database (after ETL pipeline loads data)
-- Export   : Results saved as CSVs via export_to_csv.py
-- =============================================================================

USE covid_portfolio;

-- =============================================================================
-- Query 1: Global Totals — KPI Banner (total cases, total deaths, death %)
-- Powers: BAN cards at top of Tableau dashboard
-- Note  : Sums new_cases/new_deaths to avoid double-counting cumulative totals;
--         continent IS NOT NULL filters out continent-level aggregate rows
-- =============================================================================

SELECT
    SUM(new_cases)                                    AS total_cases,
    SUM(new_deaths)                                   AS total_deaths,
    SUM(new_deaths) / NULLIF(SUM(new_cases), 0) * 100 AS death_percentage
FROM covid_deaths
WHERE continent IS NOT NULL
ORDER BY 1, 2;


-- =============================================================================
-- Query 2: Total Death Count by Continent — Bar Chart
-- Powers: Horizontal bar chart of deaths per continent
-- Note  : Uses continent IS NULL to get continent-level summary rows that
--         Our World in Data stores as location values (e.g. "Africa", "Asia")
--         Excludes World / European Union / International which are redundant
-- =============================================================================

SELECT
    location,
    SUM(new_deaths) AS total_death_count
FROM covid_deaths
WHERE continent IS NULL
  AND location NOT IN ('World', 'European Union', 'International', 'High income',
                       'Upper middle income', 'Lower middle income', 'Low income')
GROUP BY location
ORDER BY total_death_count DESC;


-- =============================================================================
-- Query 3: Highest Infection Rate per Country — Choropleth Map (static)
-- Powers: World map shaded by % of population infected
-- Note  : One row per country at peak cumulative case count
-- =============================================================================

SELECT
    location,
    population,
    MAX(total_cases)                                     AS highest_infection_count,
    MAX(total_cases / NULLIF(population, 0)) * 100       AS percent_population_infected
FROM covid_deaths
GROUP BY location, population
ORDER BY percent_population_infected DESC;


-- =============================================================================
-- Query 4: Infection Rate per Country per Date — Time-Series / Forecast Chart
-- Powers: Line chart with Tableau forecast overlay; one row per (country, date)
-- Note  : Includes date so Tableau can plot progression over time
-- =============================================================================

SELECT
    location,
    population,
    date,
    MAX(total_cases)                                     AS highest_infection_count,
    MAX(total_cases / NULLIF(population, 0)) * 100       AS percent_population_infected
FROM covid_deaths
GROUP BY location, population, date
ORDER BY percent_population_infected DESC;
