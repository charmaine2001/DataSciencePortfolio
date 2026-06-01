# COVID-19 Data Analyst Portfolio — User Guide

A step-by-step guide to setting up and running all four portfolio projects.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Project 1 — SQL & Tableau](#project-1--sql--tableau)
4. [Project 2 — ETL Pipeline](#project-2--etl-pipeline)
5. [Project 3 — ML Mortality Prediction](#project-3--ml-mortality-prediction)
6. [Project 4 — Power BI Dashboard](#project-4--power-bi-dashboard)
7. [Importing CSVs into BI Tools](#importing-csvs-into-bi-tools)
8. [Troubleshooting](#troubleshooting)

---

## Prerequisites

Install and configure the following tools before proceeding.

| Tool | Minimum Version | Download |
|------|-----------------|----------|
| Python | 3.10 | https://www.python.org/downloads/ |
| MySQL | 8.0 | https://dev.mysql.com/downloads/mysql/ |
| Tableau Public | Latest | https://public.tableau.com/en-us/s/download |
| Power BI Desktop | Latest | https://powerbi.microsoft.com/en-us/desktop/ |

Verify your installations:

```bash
python --version          # Expected: Python 3.10.x or higher
mysql --version           # Expected: mysql  Ver 8.0.x or higher
```

---

## Environment Setup

### 1. Navigate to the portfolio directory

```bash
cd "portfolio"
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the `.env` file

Copy the example file and fill in your credentials:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Open `.env` and update the values:

```ini
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password_here
DB_NAME=covid_portfolio

# Path to the folder containing CovidDeaths.xlsx and CovidVaccinations.xlsx
DATA_DIR=../My Portfolio Projects

LOG_LEVEL=INFO
```

> **Note:** `DATA_DIR` must point to the directory that contains `CovidDeaths.xlsx` and `CovidVaccinations.xlsx`. Adjust the path as needed for your system.

---

## Project 1 — SQL & Tableau

**Goal:** Explore COVID-19 data with MySQL and export query results for Tableau visualisation.

### Step 1 — Create the MySQL database schema

Open a MySQL client (MySQL Workbench, DBeaver, or the `mysql` CLI) and run the schema setup script:

```sql
SOURCE portfolio/project1_sql_tableau/sql/00_schema_setup.sql;
```

Or from the command line:

```bash
mysql -u root -p < project1_sql_tableau/sql/00_schema_setup.sql
```

This creates the `covid_portfolio` database and the `covid_deaths` and `covid_vaccinations` tables.

> **Note:** The ETL pipeline (Project 2) populates the tables with data. Run Project 2 first if you want data in the tables before exploring.

### Step 2 — Run the data exploration queries (optional)

```bash
mysql -u root -p covid_portfolio < project1_sql_tableau/sql/01_data_exploration.sql
```

These queries are designed for exploration and produce result sets demonstrating death rates, infection rates, rolling averages, and Africa/Zimbabwe-specific breakdowns.

### Step 3 — Run the Tableau export queries

```bash
mysql -u root -p covid_portfolio < project1_sql_tableau/sql/02_tableau_export_queries.sql
```

### Step 4 — Export query results to CSV

From inside the `project1_sql_tableau/` directory:

```bash
cd project1_sql_tableau

# Using environment variables from .env
python export_to_csv.py

# Or supply the database URL explicitly
python export_to_csv.py --db-url "mysql+pymysql://root:your_password@localhost/covid_portfolio"

# Override the output directory
python export_to_csv.py --output-dir "exports/"
```

Four CSV files will be created in `project1_sql_tableau/exports/`:

| File | Contents |
|------|----------|
| `Tableau_Query_1.csv` | Global totals — cases, deaths, death percentage |
| `Tableau_Query_2.csv` | Total death count by continent |
| `Tableau_Query_3.csv` | Highest infection rate by country |
| `Tableau_Query_4.csv` | Time-series infection rates by country |

### Step 5 — Create reusable views (optional)

```bash
mysql -u root -p covid_portfolio < project1_sql_tableau/sql/03_views.sql
```

This creates three views: `v_death_rates`, `v_vaccination_progress`, and `v_continental_burden`.

---

## Project 2 — ETL Pipeline

**Goal:** Extract COVID-19 data from XLSX files, clean and transform it, then load it into MySQL.

### Step 1 — Navigate to the ETL directory

```bash
cd project2_etl_pipeline
```

### Step 2 — Install ETL-specific dependencies (if not already done)

```bash
pip install -r requirements.txt
```

### Step 3 — Run the pipeline

```bash
# Using .env configuration (recommended)
python pipeline.py

# Explicitly supply paths
python pipeline.py \
  --source-dir "../../My Portfolio Projects" \
  --db-url "mysql+pymysql://root:your_password@localhost/covid_portfolio"

# Append to existing tables instead of replacing
python pipeline.py --if-exists append

# Increase logging verbosity
python pipeline.py --log-level DEBUG
```

**Available arguments:**

| Argument | Default | Description |
|----------|---------|-------------|
| `--source-dir` | `DATA_DIR` from `.env` | Folder containing the XLSX data files |
| `--deaths-file` | `CovidDeaths.xlsx` | Deaths dataset filename |
| `--vaccinations-file` | `CovidVaccinations.xlsx` | Vaccinations dataset filename |
| `--db-url` | Built from `.env` DB_* vars | SQLAlchemy connection URL |
| `--if-exists` | `replace` | `replace` or `append` |
| `--log-level` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `--log-file` | `pipeline.log` | Path to the log file |

### Step 4 — Verify the pipeline succeeded

```bash
# Check the log file for errors
type pipeline.log

# Verify row counts in MySQL
mysql -u root -p covid_portfolio -e "SELECT COUNT(*) FROM covid_deaths;"
mysql -u root -p covid_portfolio -e "SELECT COUNT(*) FROM covid_vaccinations;"
```

Expected: `covid_deaths` should contain at least 85,000 rows.

---

## Project 3 — ML Mortality Prediction

**Goal:** Train machine learning models that predict COVID-19 mortality rates from vaccination and socioeconomic features.

### Option A — Run the CLI entry point (`main.py`)

From inside the `project3_ml_mortality/` directory:

```bash
cd project3_ml_mortality

# Load data from the shared data directory
python main.py --data-dir "../../My Portfolio Projects"

# Use explicit file paths
python main.py \
  --deaths-path "../../My Portfolio Projects/CovidDeaths.xlsx" \
  --vax-path "../../My Portfolio Projects/CovidVaccinations.xlsx"

# Use the merged CSV output from the ETL pipeline
python main.py --combined-path "../project2_etl_pipeline/covid_combined.csv"

# Override output directories
python main.py \
  --data-dir "../../My Portfolio Projects" \
  --output-dir outputs/ \
  --models-dir models/
```

On success, the following files are created:

| File | Description |
|------|-------------|
| `outputs/feature_importance.png` | Bar chart of the most predictive features |
| `outputs/predictions_vs_actual.png` | Scatter plot comparing predicted vs actual death rates |
| `models/best_model.pkl` | Serialised best-performing model |

### Option B — Run the Jupyter Notebook

The notebook walks through the full analysis with narrative explanations and charts.

```bash
# From the project3_ml_mortality directory
cd project3_ml_mortality

# Launch Jupyter
jupyter notebook notebooks/vaccination_impact_ml.ipynb
```

Your browser will open the notebook. Run all cells from the **Kernel** menu:

```
Kernel → Restart & Run All
```

The notebook covers:
1. Business problem statement
2. Data loading and exploratory data analysis (EDA)
3. Correlation heatmap
4. Feature engineering
5. Model training (Linear Regression, Random Forest, Gradient Boosting)
6. Results and metric comparison
7. Interpretation and Africa/Zimbabwe context

---

## Project 4 — Power BI Dashboard

**Goal:** Prepare clean, Power BI-compatible CSV exports for building an interactive COVID-19 dashboard.

### Step 1 — Navigate to the data prep directory

```bash
cd project4_powerbi/data_prep
```

### Step 2 — Run the data preparation script

```bash
python prepare_data.py
```

The script automatically reads `CovidDeaths.xlsx` and `CovidVaccinations.xlsx` from the `DATA_DIR` configured in your `.env` file.

### Step 3 — Verify the exports

Four CSV files are written to `project4_powerbi/exports/`:

| File | Contents |
|------|----------|
| `covid_summary.csv` | Latest snapshot per country (~200 rows) with KPI columns |
| `vaccination_progress.csv` | Monthly vaccination rollout by location and continent |
| `regional_analysis.csv` | Continent-level aggregates |
| `country_timeseries.csv` | Daily data for the top 20 countries + Zimbabwe, with 7-day rolling averages |

All date columns are in `YYYY-MM-DD` format for direct Power BI compatibility.

---

## Importing CSVs into BI Tools

### Tableau Public

1. Open **Tableau Public**.
2. Under **Connect**, select **Text File**.
3. Browse to `project1_sql_tableau/exports/` and open `Tableau_Query_1.csv`.
4. Repeat for the remaining three query CSV files. Drag each onto the canvas as a separate data source, or use **New Union** / **Relationships** to join them.
5. Build your visualisations:
   - **Query 1** → KPI scorecards (global totals).
   - **Query 2** → Bar chart by continent.
   - **Query 3** → World map (country-level infection rates).
   - **Query 4** → Line chart (infection rate over time per country).
6. Save and publish to your Tableau Public profile via **File → Save to Tableau Public**.

> **Tip:** When prompted about data types, ensure the `date` column is recognised as **Date** and numeric columns are not imported as strings.

### Power BI Desktop

1. Open **Power BI Desktop**.
2. Click **Get Data → Text/CSV**.
3. Browse to `project4_powerbi/exports/` and import each CSV file:
   - `covid_summary.csv`
   - `vaccination_progress.csv`
   - `regional_analysis.csv`
   - `country_timeseries.csv`
4. In the **Power Query Editor**, verify that date columns (`date`, `month`) are set to **Date** type (not Text).
5. Click **Close & Apply**.
6. Create relationships between tables using the `location` and `date` columns where applicable (the **Model** view).
7. Build your report pages:
   - **Overview page** — cards from `covid_summary.csv` (total cases, deaths, vax rate).
   - **Regional page** — bar/column charts from `regional_analysis.csv`.
   - **Timeline page** — line charts from `country_timeseries.csv` (rolling 7-day averages).
   - **Vaccination page** — area charts from `vaccination_progress.csv`.
8. Publish to the Power BI Service via **Home → Publish** (requires a free Power BI account).

---

## Troubleshooting

### `ModuleNotFoundError` when running any Python script

Ensure the virtual environment is active and dependencies are installed:

```bash
# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

---

### MySQL connection errors (`Can't connect to MySQL server`)

- Confirm MySQL is running: open **MySQL Workbench** or run `mysql -u root -p`.
- Check `DB_HOST`, `DB_PORT`, `DB_USER`, and `DB_PASSWORD` in your `.env` file.
- On Windows, ensure the MySQL service is started via **Services** or **MySQL Notifier**.

---

### `ERROR: Source file not found` in the ETL pipeline or ML script

- Verify the `DATA_DIR` value in `.env` points to the folder containing `CovidDeaths.xlsx` and `CovidVaccinations.xlsx`.
- Use an absolute path if a relative path is causing issues:
  ```ini
  DATA_DIR=C:\Users\YourName\Documents\My Portfolio Projects
  ```

---

### `Access denied for user 'root'@'localhost'`

Your MySQL password in `.env` is incorrect. Reset it or use a dedicated MySQL user:

```sql
CREATE USER 'portfolio_user'@'localhost' IDENTIFIED BY 'secure_password';
GRANT ALL PRIVILEGES ON covid_portfolio.* TO 'portfolio_user'@'localhost';
FLUSH PRIVILEGES;
```

Then update `.env`:

```ini
DB_USER=portfolio_user
DB_PASSWORD=secure_password
```

---

### Tableau shows blank map / no data

- Ensure you used **Text File** (not Excel) as the data source.
- Check that the `location` or `country` column is assigned the **Geographic Role → Country/Region** in Tableau (right-click the field in the Data pane).

---

### Power BI date columns imported as text

In the **Power Query Editor**, select the date column, then go to **Transform → Data Type → Date**. Click **Replace Current** when prompted.

---

### Jupyter Notebook kernel not found

Install the kernel for the current virtual environment:

```bash
python -m ipykernel install --user --name=covid-portfolio --display-name "COVID Portfolio"
```

Then in the notebook, switch the kernel via **Kernel → Change Kernel → COVID Portfolio**.

---

### ML model R² is very low or negative

- The dataset may have significant missing values for your target country set. Run with `--log-level DEBUG` to see how many rows are being dropped.
- Ensure the ETL pipeline has been run first so the MySQL tables are populated with complete data.
- Check that both XLSX files originate from the same Our World in Data snapshot (mismatched versions can cause join failures).
