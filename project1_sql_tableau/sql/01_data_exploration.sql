-- =============================================================================
-- Project 1: COVID-19 SQL Data Exploration & Tableau Dashboard
-- File     : 01_data_exploration.sql
-- Purpose  : Explore COVID-19 deaths and vaccination data using MySQL 8.0
-- Target   : MySQL 8.0+  |  Database: covid_portfolio
-- Source   : Ported from SQL Server "COVID Portfolio Project - Data Exploration.sql"
--            Extended with MySQL-specific queries and Africa/Zimbabwe focus
-- Skills   : JOINs, CTEs, Temp Tables, Window Functions, Aggregate Functions,
--            Views, Stored Procedures, Rolling Averages, RANK()
-- =============================================================================

USE covid_portfolio;

-- =============================================================================
-- SECTION 1: INITIAL DATA REVIEW
-- =============================================================================

-- Full dataset scan (country-level rows only, ordered by location and date)
SELECT *
FROM covid_deaths
WHERE continent IS NOT NULL
ORDER BY location, date;


-- Columns used as starting point for analysis
SELECT location, date, total_cases, new_cases, total_deaths, population
FROM covid_deaths
WHERE continent IS NOT NULL
ORDER BY location, date;


-- =============================================================================
-- SECTION 2: TOTAL CASES vs TOTAL DEATHS
-- Shows the likelihood of dying if you contract COVID in your country
-- =============================================================================

SELECT
    location,
    date,
    total_cases,
    total_deaths,
    (total_deaths / total_cases) * 100 AS DeathPercentage
FROM covid_deaths
WHERE location LIKE '%states%'
  AND continent IS NOT NULL
ORDER BY location, date;


-- =============================================================================
-- SECTION 3: TOTAL CASES vs POPULATION
-- Shows what percentage of the population was infected with COVID
-- =============================================================================

SELECT
    location,
    date,
    population,
    total_cases,
    (total_cases / population) * 100 AS PercentPopulationInfected
FROM covid_deaths
ORDER BY location, date;


-- =============================================================================
-- SECTION 4: COUNTRIES WITH HIGHEST INFECTION RATE vs POPULATION
-- =============================================================================

SELECT
    location,
    population,
    MAX(total_cases)                      AS HighestInfectionCount,
    MAX((total_cases / population)) * 100 AS PercentPopulationInfected
FROM covid_deaths
GROUP BY location, population
ORDER BY PercentPopulationInfected DESC;


-- =============================================================================
-- SECTION 5: COUNTRIES WITH HIGHEST DEATH COUNT PER POPULATION
-- CAST to SIGNED ensures numeric comparison when column may be stored as text
-- =============================================================================

SELECT
    location,
    MAX(CAST(total_deaths AS SIGNED)) AS TotalDeathCount
FROM covid_deaths
WHERE continent IS NOT NULL
GROUP BY location
ORDER BY TotalDeathCount DESC;


-- =============================================================================
-- SECTION 6: CONTINENTAL BREAKDOWN
-- Continents with the highest total death count
-- =============================================================================

SELECT
    continent,
    MAX(CAST(total_deaths AS SIGNED)) AS TotalDeathCount
FROM covid_deaths
WHERE continent IS NOT NULL
GROUP BY continent
ORDER BY TotalDeathCount DESC;


-- =============================================================================
-- SECTION 7: GLOBAL AGGREGATE NUMBERS
-- Worldwide totals for cases, deaths, and overall death percentage
-- =============================================================================

SELECT
    SUM(new_cases)                                          AS total_cases,
    SUM(CAST(new_deaths AS SIGNED))                         AS total_deaths,
    SUM(CAST(new_deaths AS SIGNED)) / SUM(new_cases) * 100 AS DeathPercentage
FROM covid_deaths
WHERE continent IS NOT NULL
ORDER BY total_cases, total_deaths;


-- =============================================================================
-- SECTION 8: TOTAL POPULATION vs VACCINATIONS (JOIN + WINDOW FUNCTION)
-- Shows the rolling count of people vaccinated per country over time
-- =============================================================================

SELECT
    dea.continent,
    dea.location,
    dea.date,
    dea.population,
    vac.new_vaccinations,
    SUM(vac.new_vaccinations)
        OVER (PARTITION BY dea.location ORDER BY dea.location, dea.date)
        AS RollingPeopleVaccinated
FROM covid_deaths dea
JOIN covid_vaccinations vac
    ON dea.location = vac.location
    AND dea.date    = vac.date
WHERE dea.continent IS NOT NULL
ORDER BY dea.location, dea.date;


-- =============================================================================
-- SECTION 9: CTE — ROLLING VACCINATION % OF POPULATION
-- Uses a CTE to reference the rolling sum as a derived column for the ratio
-- =============================================================================

WITH PopvsVac (Continent, Location, Date, Population, New_Vaccinations, RollingPeopleVaccinated) AS
(
    SELECT
        dea.continent,
        dea.location,
        dea.date,
        dea.population,
        vac.new_vaccinations,
        SUM(vac.new_vaccinations)
            OVER (PARTITION BY dea.location ORDER BY dea.location, dea.date)
            AS RollingPeopleVaccinated
    FROM covid_deaths dea
    JOIN covid_vaccinations vac
        ON dea.location = vac.location
        AND dea.date    = vac.date
    WHERE dea.continent IS NOT NULL
)
SELECT
    *,
    (RollingPeopleVaccinated / Population) * 100 AS PercentPopulationVaccinated
FROM PopvsVac;


-- =============================================================================
-- SECTION 10: TEMPORARY TABLE — ROLLING VACCINATION % OF POPULATION
-- Equivalent of SQL Server #PercentPopulationVaccinated temp table
-- =============================================================================

DROP TEMPORARY TABLE IF EXISTS PercentPopulationVaccinated;

CREATE TEMPORARY TABLE PercentPopulationVaccinated
(
    Continent               VARCHAR(255),
    Location                VARCHAR(255),
    Date                    DATE,
    Population              DECIMAL(20, 2),
    New_Vaccinations        DECIMAL(20, 2),
    RollingPeopleVaccinated DECIMAL(20, 2)
);

INSERT INTO PercentPopulationVaccinated
SELECT
    dea.continent,
    dea.location,
    dea.date,
    dea.population,
    vac.new_vaccinations,
    SUM(vac.new_vaccinations)
        OVER (PARTITION BY dea.location ORDER BY dea.location, dea.date)
        AS RollingPeopleVaccinated
FROM covid_deaths dea
JOIN covid_vaccinations vac
    ON dea.location = vac.location
    AND dea.date    = vac.date;

SELECT
    *,
    (RollingPeopleVaccinated / Population) * 100 AS PercentPopulationVaccinated
FROM PercentPopulationVaccinated;


-- =============================================================================
-- SECTION 11: CREATE VIEW — PERCENT POPULATION VACCINATED
-- Stored for later use in Tableau export queries and dashboards
-- =============================================================================

DROP VIEW IF EXISTS PercentPopulationVaccinated_View;

CREATE VIEW PercentPopulationVaccinated_View AS
SELECT
    dea.continent,
    dea.location,
    dea.date,
    dea.population,
    vac.new_vaccinations,
    SUM(vac.new_vaccinations)
        OVER (PARTITION BY dea.location ORDER BY dea.location, dea.date)
        AS RollingPeopleVaccinated
FROM covid_deaths dea
JOIN covid_vaccinations vac
    ON dea.location = vac.location
    AND dea.date    = vac.date
WHERE dea.continent IS NOT NULL;


-- =============================================================================
-- SECTION 12 (NEW — MySQL): 7-DAY ROLLING AVERAGE OF NEW CASES PER COUNTRY
-- Uses a window frame of ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
-- Useful for smoothing daily spikes in surveillance data
-- =============================================================================

SELECT
    location,
    date,
    new_cases,
    AVG(new_cases)
        OVER (
            PARTITION BY location
            ORDER BY date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS rolling_7d_avg_new_cases
FROM covid_deaths
WHERE continent IS NOT NULL
ORDER BY location, date;


-- =============================================================================
-- SECTION 13 (NEW — MySQL): CONTINENT-LEVEL VACCINATION UPTAKE RANKING
-- Ranks countries within each continent by vaccination rate (% of population)
-- Uses RANK() window function; NULL vax_rate rows are excluded
-- =============================================================================

SELECT
    dea.continent,
    dea.location,
    dea.population,
    MAX(vac.people_vaccinated)                                   AS PeopleVaccinated,
    MAX(vac.people_vaccinated) / dea.population * 100           AS VaxRatePct,
    RANK() OVER (
        PARTITION BY dea.continent
        ORDER BY MAX(vac.people_vaccinated) / dea.population DESC
    )                                                            AS ContinentRank
FROM covid_deaths dea
JOIN covid_vaccinations vac
    ON dea.location = vac.location
    AND dea.date    = vac.date
WHERE dea.continent IS NOT NULL
  AND vac.people_vaccinated IS NOT NULL
  AND dea.population > 0
GROUP BY dea.continent, dea.location, dea.population
ORDER BY dea.continent, ContinentRank;


-- =============================================================================
-- SECTION 14 (NEW — MySQL): STORED PROCEDURE — COUNTRY DRILL-DOWN
-- Accepts a country name and returns a full profile:
--   • daily case/death trend
--   • death rate over time
--   • rolling 7-day average of new cases
--   • vaccination progress
-- Usage: CALL GetCountryProfile('Zimbabwe');
-- =============================================================================

DROP PROCEDURE IF EXISTS GetCountryProfile;

DELIMITER $$

CREATE PROCEDURE GetCountryProfile(IN p_location VARCHAR(100))
BEGIN
    SELECT
        dea.location,
        dea.date,
        dea.total_cases,
        dea.new_cases,
        AVG(dea.new_cases)
            OVER (
                PARTITION BY dea.location
                ORDER BY dea.date
                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
            )                                              AS rolling_7d_new_cases,
        dea.total_deaths,
        dea.new_deaths,
        CASE
            WHEN dea.total_cases > 0
            THEN (dea.total_deaths / dea.total_cases) * 100
            ELSE NULL
        END                                                AS DeathRatePct,
        vac.new_vaccinations,
        SUM(vac.new_vaccinations)
            OVER (
                PARTITION BY dea.location
                ORDER BY dea.date
            )                                              AS RollingPeopleVaccinated,
        CASE
            WHEN dea.population > 0
            THEN SUM(vac.new_vaccinations)
                     OVER (PARTITION BY dea.location ORDER BY dea.date)
                 / dea.population * 100
            ELSE NULL
        END                                                AS RollingVaxPct
    FROM covid_deaths dea
    JOIN covid_vaccinations vac
        ON dea.location = vac.location
        AND dea.date    = vac.date
    WHERE dea.location = p_location
      AND dea.continent IS NOT NULL
    ORDER BY dea.date;
END$$

DELIMITER ;


-- =============================================================================
-- SECTION 15 (NEW — Africa / Zimbabwe Focus)
-- Dedicated queries for the African continent and Zimbabwe specifically
-- Contextualises findings for health analytics in the African setting
-- =============================================================================

-- 15a. African countries: highest death count
SELECT
    location,
    MAX(CAST(total_deaths AS SIGNED)) AS TotalDeathCount,
    MAX(total_cases)                  AS TotalCases,
    MAX(population)                   AS Population,
    MAX(CAST(total_deaths AS SIGNED)) / MAX(total_cases) * 100 AS DeathRatePct
FROM covid_deaths
WHERE continent = 'Africa'
GROUP BY location
ORDER BY TotalDeathCount DESC;


-- 15b. Zimbabwe: full daily case and death timeline
SELECT
    location,
    date,
    total_cases,
    new_cases,
    total_deaths,
    new_deaths,
    CASE
        WHEN total_cases > 0 THEN (total_deaths / total_cases) * 100
        ELSE NULL
    END AS DeathRatePct,
    population,
    (total_cases / population) * 100 AS InfectionRatePct
FROM covid_deaths
WHERE location = 'Zimbabwe'
ORDER BY date;


-- 15c. Zimbabwe: vaccination rollout over time
SELECT
    dea.location,
    dea.date,
    dea.population,
    vac.new_vaccinations,
    vac.people_vaccinated,
    vac.people_fully_vaccinated,
    vac.people_vaccinated / dea.population * 100      AS VaxRatePct,
    vac.people_fully_vaccinated / dea.population * 100 AS FullyVaxRatePct,
    SUM(vac.new_vaccinations)
        OVER (PARTITION BY dea.location ORDER BY dea.date) AS RollingNewVaccinations
FROM covid_deaths dea
JOIN covid_vaccinations vac
    ON dea.location = vac.location
    AND dea.date    = vac.date
WHERE dea.location = 'Zimbabwe'
ORDER BY dea.date;


-- 15d. Africa vs other continents: continental death rate comparison
SELECT
    continent,
    SUM(new_cases)                                          AS TotalNewCases,
    SUM(CAST(new_deaths AS SIGNED))                         AS TotalNewDeaths,
    SUM(CAST(new_deaths AS SIGNED)) / SUM(new_cases) * 100 AS DeathPercentage,
    COUNT(DISTINCT location)                                AS CountriesReporting
FROM covid_deaths
WHERE continent IS NOT NULL
GROUP BY continent
ORDER BY DeathPercentage DESC;


-- 15e. Africa: 7-day rolling average of new cases per country
SELECT
    location,
    date,
    new_cases,
    AVG(new_cases)
        OVER (
            PARTITION BY location
            ORDER BY date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS rolling_7d_avg_new_cases
FROM covid_deaths
WHERE continent = 'Africa'
ORDER BY location, date;


-- 15f. Zimbabwe: call country drill-down stored procedure
CALL GetCountryProfile('Zimbabwe');


-- =============================================================================
-- END OF SCRIPT
-- =============================================================================
