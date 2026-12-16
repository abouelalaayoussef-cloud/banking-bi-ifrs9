SELECT 'dim_date' AS table_name, COUNT(*) AS row_count FROM dim_date
UNION ALL
SELECT 'dim_client', COUNT(*) FROM dim_client
UNION ALL
SELECT 'dim_agence_region', COUNT(*) FROM dim_agence_region
UNION ALL
SELECT 'dim_produit_credit', COUNT(*) FROM dim_produit_credit
UNION ALL
SELECT 'fact_octroi_credit', COUNT(*) FROM fact_octroi_credit
UNION ALL
SELECT 'fact_suivi_mensuel', COUNT(*) FROM fact_suivi_mensuel;