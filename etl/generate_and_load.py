import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

# ==========================================
# 1. DATABASE CONNECTION SETUP
# ==========================================
DB_USER = "postgres"
DB_PASSWORD = "root"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "moroccan_banking_bi"

connection_string = (
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)
engine = create_engine(connection_string)

print("Connected to PostgreSQL successfully!")

# ==========================================
# 2. RESET EXISTING DATA FOR IDEMPOTENT RE-RUNS
# ==========================================
with engine.begin() as conn:
    conn.execute(
        text(
            """
            TRUNCATE TABLE
                fact_suivi_mensuel,
                fact_octroi_credit,
                dim_date,
                dim_client,
                dim_agence_region,
                dim_produit_credit
            RESTART IDENTITY CASCADE;
            """
        )
    )
print("Existing tables truncated and sequences reset!")

# ==========================================
# 3. GENERATE & TRANSFORM DIMENSION DATA
# ==========================================
np.random.seed(42)

# --- A. Dim_Date ---
dates = pd.date_range(start="2023-01-31", end="2026-10-31", freq="ME")
df_dim_date = pd.DataFrame(
    {
        "full_date": dates,
        "mois": dates.strftime("%B"),
        "trimestre": "Q" + dates.quarter.astype(str),
        "annee": dates.year,
        "est_periode_ramadan": dates.month.isin([3, 4]),
    }
)

# --- B. Dim_Client ---
csp_list = [
    "Fonctionnaire",
    "Salarié du Privé",
    "Profession Libérale",
    "Commerçant / TPE",
    "Retraité",
]
revenu_brackets = ["< 6,000 MAD", "6,000 - 15,000 MAD", "> 15,000 MAD"]

df_dim_client = pd.DataFrame(
    {
        "client_id": [f"CLI_{i:05d}" for i in range(1, 301)],
        "csp": np.random.choice(csp_list, 300, p=[0.35, 0.40, 0.10, 0.10, 0.05]),
        "tranche_revenue_mad": np.random.choice(
            revenu_brackets, 300, p=[0.25, 0.55, 0.20]
        ),
    }
)

# --- C. Dim_Agence_Region ---
regions_maroc = [
    "Casablanca-Settat",
    "Rabat-Salé-Kénitra",
    "Tanger-Tétouan-Al Hoceïma",
    "Marrakech-Safi",
    "Fès-Meknès",
    "Souss-Massa",
]
df_dim_agence = pd.DataFrame(
    {
        "code_agence": [f"AG_{i:03d}" for i in range(1, 21)],
        "nom_agence": [f"Agence Atlas {i}" for i in range(1, 21)],
        "region_maroc": np.random.choice(regions_maroc, 20),
    }
)

# --- D. Dim_Produit_Credit ---
df_dim_produit = pd.DataFrame(
    {
        "code_produit": ["PRD_IMM", "PRD_CON", "PRD_AUT", "PRD_PME"],
        "libelle_produit": [
            "Crédit Immobilier (Damane Tamwil)",
            "Crédit à la Consommation",
            "Crédit Automobile",
            "Crédit d'Investissement PME",
        ],
        "type_taux": ["Fixe", "Fixe", "Variable", "Variable"],
    }
)

# ==========================================
# 4. LOAD DIMENSIONS INTO POSTGRESQL FIRST
# ==========================================
df_dim_date.to_sql(
    "dim_date", engine, if_exists="append", index=False, method="multi"
)
df_dim_client.to_sql(
    "dim_client", engine, if_exists="append", index=False, method="multi"
)
df_dim_agence.to_sql(
    "dim_agence_region",
    engine,
    if_exists="append",
    index=False,
    method="multi",
)
df_dim_produit.to_sql(
    "dim_produit_credit",
    engine,
    if_exists="append",
    index=False,
    method="multi",
)

print("Dimension tables loaded successfully!")

# ==========================================
# 5. FETCH GENERATED KEYS & LOAD FACT TABLES
# ==========================================
client_sk_map = pd.read_sql("SELECT client_sk FROM dim_client", engine)
agence_sk_map = pd.read_sql("SELECT agence_sk FROM dim_agence_region", engine)
produit_sk_map = pd.read_sql("SELECT produit_sk FROM dim_produit_credit", engine)
date_sk_map = pd.read_sql(
    "SELECT date_sk FROM dim_date ORDER BY full_date", engine
)

n_loans = 1500
np.random.seed(100)

df_octroi = pd.DataFrame(
    {
        "client_sk": np.random.choice(client_sk_map["client_sk"], n_loans),
        "agence_sk": np.random.choice(agence_sk_map["agence_sk"], n_loans),
        "produit_sk": np.random.choice(produit_sk_map["produit_sk"], n_loans),
        "date_octroi_sk": np.random.choice(
            date_sk_map["date_sk"].head(12), n_loans
        ),
        "montant_accorde_mad": np.random.uniform(
            50000, 1800000, n_loans
        ).round(2),
        "taux_interet_annuel": np.random.uniform(
            0.0425, 0.0750, n_loans
        ).round(4),
        "duree_mois": np.random.choice([12, 24, 60, 120, 240], n_loans),
    }
)

df_octroi.to_sql(
    "fact_octroi_credit", engine, if_exists="append", index=False, method="multi"
)
print("Fact_Octroi_Credit loaded successfully!")

# Read back inserted loans with their generated octroi_sk
loans_db = pd.read_sql(
    "SELECT octroi_sk, client_sk, agence_sk, produit_sk, montant_accorde_mad FROM fact_octroi_credit",
    engine,
)

# Build monthly snapshots across recent dates
snapshot_dates = date_sk_map["date_sk"].tail(6).tolist()
snapshots = []
np.random.seed(202)

for snap_sk in snapshot_dates:
    batch = loans_db.copy()
    batch["date_snapshot_sk"] = snap_sk
    decay = np.random.uniform(0.55, 0.96, len(batch))
    batch["encours_brut_mad"] = (batch["montant_accorde_mad"] * decay).round(2)
    batch["jours_de_retard"] = np.random.choice(
        [0, 15, 45, 75, 120], len(batch), p=[0.78, 0.08, 0.06, 0.04, 0.04]
    )
    batch["status_ifrs9"] = np.where(
        batch["jours_de_retard"] <= 30,
        1,
        np.where(batch["jours_de_retard"] <= 90, 2, 3),
    )
    ecl_rate = np.where(
        batch["status_ifrs9"] == 1,
        0.005,
        np.where(batch["status_ifrs9"] == 2, 0.04, 0.35),
    )
    batch["provision_ecl_mad"] = (batch["encours_brut_mad"] * ecl_rate).round(
        2
    )
    snapshots.append(
        batch[
            [
                "date_snapshot_sk",
                "octroi_sk",
                "client_sk",
                "agence_sk",
                "produit_sk",
                "encours_brut_mad",
                "jours_de_retard",
                "status_ifrs9",
                "provision_ecl_mad",
            ]
        ]
    )

df_suivi = pd.concat(snapshots, ignore_index=True)
df_suivi.to_sql(
    "fact_suivi_mensuel",
      engine,
        if_exists="append",
          index=False,
            method="multi",
            chunksize=500,
)
print("Fact_Suivi_Mensuel loaded successfully!")