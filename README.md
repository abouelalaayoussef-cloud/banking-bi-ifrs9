# Moroccan Banking & IFRS 9 Credit Risk BI

End-to-end Business Intelligence and Decision Support (SIAD) solution designed to monitor commercial loan origination and monthly credit risk exposure in a Moroccan retail & SME banking context aligned with **Bank Al-Maghrib** supervision and **IFRS 9** provisioning standards.

---

## Business Objectives

- **1. Activité & Octroi:** Track originated credit volume (`MAD`), loan count, weighted average annual interest rate, regional distribution across Morocco, and seasonal demand shifts during Ramadan.

![Activite & Octroi](docs/screenshots/page1_activite_octroi.png)

- **2. Risque & IFRS 9:** Track gross portfolio exposure (`Encours Brut`), non-performing loan ratio (`NPL %`), Expected Credit Loss (`ECL`) provisions, risk concentration by socio-professional category (`CSP`), and branch-level risk watchlists.

![Risque IFRS9](docs/screenshots/page2_risque_ifrs9.png)

---

## Architecture & Tech Stack

| Layer | Tools & Stack | Key Responsibilities |
| :--- | :--- | :--- |
| **Data Warehouse** | PostgreSQL (`moroccan_banking_bi`) | Star schema with 4 conformed dimensions and 2 fact tables (transaction grain + periodic monthly snapshot). |
| **ETL Pipeline** | Python (`Pandas`, `NumPy`, `SQLAlchemy`, `python-dotenv`) | Reproducible synthetic loan originations and multi-month risk snapshots loaded via `.env` credentials. |
| **Semantic Layer & BI** | Power BI Desktop, DAX | Role-playing dates via `USERELATIONSHIP`, weighted averages, latest-snapshot evaluation, and IFRS 9 Stage 1–3 metrics. |
| **Schema Modeling** | Visual Paradigm 17 | Entity-Relationship and star-schema diagramming. |

---

## Data Model

![Star Schema ERD](docs/star_schema_erd.png)

| Table | Type | Grain & Key Columns |
| :--- | :--- | :--- |
| `fact_octroi_credit` | Transaction Fact | One row per originated loan (`1,500` loans): `montant_accorde_mad`, `taux_interet_annuel`, `duree_mois`. |
| `fact_suivi_mensuel` | Periodic Snapshot Fact | Monthly portfolio tracking: `encours_brut_mad`, `jours_de_retard`, `status_ifrs9` (Stages 1–3), `provision_ecl_mad`. |
| `dim_date` | Dimension | Calendar hierarchy (`full_date`, `mois`, `trimestre`, `annee`) and seasonality flag (`est_periode_ramadan`). |
| `dim_client` | Dimension | Customer socio-professional category (`csp`) and income bracket (`tranche_revenue_mad`). |
| `dim_agence_region` | Dimension | Branch network (`AG_001`–`AG_020`) across 6 Moroccan regions. |
| `dim_produit_credit` | Dimension | Credit products (`Immobilier`, `Consommation`, `Automobile`, `Investissement PME`) and rate type (`Fixe` / `Variable`). |

### Power BI Model View

![Power BI Model View](docs/screenshots/model_view_star_schema.png)

---

## Core DAX Measures

### Production Crédits (MAD)
Role-playing origination date activated via `USERELATIONSHIP`:

```dax
Production Crédits (MAD) =
CALCULATE(
    SUM('public fact_octroi_credit'[montant_accorde_mad]),
    USERELATIONSHIP('public dim_date'[date_sk], 'public fact_octroi_credit'[date_octroi_sk])
)
```

### Taux Moyen Pondéré
Principal-weighted average annual interest rate across originated loans:

```dax
Taux Moyen Pondéré =
CALCULATE(
    DIVIDE(
        SUMX(
            'public fact_octroi_credit',
            'public fact_octroi_credit'[montant_accorde_mad] * 'public fact_octroi_credit'[taux_interet_annuel]
        ),
        SUM('public fact_octroi_credit'[montant_accorde_mad])
    ),
    USERELATIONSHIP('public dim_date'[date_sk], 'public fact_octroi_credit'[date_octroi_sk])
)
```

### Taux de Contentieux (NPL %)
Stage 3 exposure share over total gross exposure on the latest snapshot:

```dax
Taux de Contentieux (NPL %) =
VAR LatestDate = MAX('public dim_date'[date_sk])
VAR Stage3 =
    CALCULATE(
        SUM('public fact_suivi_mensuel'[encours_brut_mad]),
        'public fact_suivi_mensuel'[status_ifrs9] = 3,
        'public dim_date'[date_sk] = LatestDate
    )
VAR TotalEncours =
    CALCULATE(
        SUM('public fact_suivi_mensuel'[encours_brut_mad]),
        'public dim_date'[date_sk] = LatestDate
    )
RETURN
    DIVIDE(COALESCE(Stage3, 0), TotalEncours)
```

### Taux de Couverture ECL
ECL provision coverage over gross portfolio exposure on the latest snapshot:

```dax
Taux de Couverture ECL =
VAR LatestDate = MAX('public dim_date'[date_sk])
VAR TotalECL =
    CALCULATE(
        SUM('public fact_suivi_mensuel'[provision_ecl_mad]),
        'public dim_date'[date_sk] = LatestDate
    )
VAR TotalEncours =
    CALCULATE(
        SUM('public fact_suivi_mensuel'[encours_brut_mad]),
        'public dim_date'[date_sk] = LatestDate
    )
RETURN
    DIVIDE(TotalECL, TotalEncours)
```

---

## Dashboard Preview

### 1. Activité & Octroi
Tracks originated credit volume, loan count, weighted average interest rates, regional performance, and Ramadan vs. non-Ramadan demand with interactive region and product slicers.

### 2. Risque & IFRS 9
Monitors gross exposure, NPL ratio, ECL provisions, IFRS 9 stage distribution across socio-professional categories (`CSP`), monthly NPL trends, and branch-level risk metrics.

---

## Repository Structure

```text
banking-bi-ifrs9/
├── .env.example
├── .gitignore
├── README.md
├── sql/
│   └── 01_create_star_schema.sql
├── etl/
│   └── generate_and_load.py
├── powerbi/
│   └── Moroccan_Banking_BI.pbix
└── docs/
    ├── star_schema_erd.png
    └── screenshots/
        ├── model_view_star_schema.png
        ├── page1_activite_octroi.png
        └── page2_risque_ifrs9.png
```

---

## How to Run Locally

1. **Create the PostgreSQL database and schema:**

   ```bash
   psql -U postgres -c "CREATE DATABASE moroccan_banking_bi;"
   psql -U postgres -d moroccan_banking_bi -f sql/01_create_star_schema.sql
   ```

2. **Configure environment variables:**

   ```bash
   cp .env.example .env
   # Update DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, and DB_NAME in .env
   ```

3. **Install dependencies and run the Python ETL pipeline:**

   ```bash
   pip install pandas numpy sqlalchemy psycopg2-binary python-dotenv
   python etl/generate_and_load.py
   ```

4. **Open and refresh the Power BI report:**

   Open `powerbi/Moroccan_Banking_BI.pbix` in **Power BI Desktop** and click **Refresh** to load the latest PostgreSQL data.