"""Load Central Bank payment files, run SQL, and export Tableau tables."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
TABLEAU = ROOT / "data" / "tableau"
OUTPUTS = ROOT / "outputs"
SQL = ROOT / "sql"

TERMINAL_MAP = {
    "World (all entities, including reference area, including IO)": "World",
    "Domestic (home or reference area)": "Domestic",
    "Rest of the World": "Rest of world",
}
REMOTE_MAP = {
    "Initiated either via remote or non-remote channel": "All",
    "Initiated via non-remote channel": "POS",
    "Intiated via remote channel": "Online",
}
TXN_MAP = {
    "Card payments": "Card payments",
    "Cash withdrawals using cards": "Cash withdrawals",
    "Card payments, contactless": "Card payments, contactless",
}
FRAUD_MAP = {
    "Not applicable (total transactions including both non-fraud and fraud)": "Total",
    "Fraud": "Fraud",
}


def read_csv(name: str) -> pd.DataFrame:
    frame = pd.read_csv(RAW / name)
    frame.columns = [column.strip() for column in frame.columns]
    return frame


def load_card_payments() -> pd.DataFrame:
    frame = read_csv("mpcp_cardpayments.csv")
    return pd.DataFrame(
        {
            "reporting_period": frame["REPORTINGPERIOD"],
            "terminal_location": frame["TRMNL_LCTN_DESC"].map(TERMINAL_MAP),
            "transaction_type": frame["TYP_TRNSCTN_DESC"].map(TXN_MAP),
            "remote_channel": frame["RMT_INTTN_DESC"].map(REMOTE_MAP),
            "unit_measure": frame["UNIT_MEASURE"],
            "observation": pd.to_numeric(frame["OBSERVATION"], errors="coerce"),
        }
    )


def load_county_payments() -> pd.DataFrame:
    frame = read_csv("mpcy_cardpaymentsbycounty.csv")
    return pd.DataFrame(
        {
            "reporting_period": frame["REPORTINGPERIOD"],
            "county_name": frame["COUNTY_DESC"],
            "transaction_type": frame["TYP_TRNSCTN_DESC"].map(TXN_MAP).fillna(frame["TYP_TRNSCTN_DESC"]),
            "initiation_channel": frame["INTTN_CHNNL_DESC"],
            "remote_channel": frame["RMT_INTTN_DESC"].map(REMOTE_MAP),
            "unit_measure": frame["UNIT_MEASURE"],
            "observation": pd.to_numeric(frame["OBSERVATION"], errors="coerce"),
        }
    )


def load_merchant_payments() -> pd.DataFrame:
    frame = read_csv("mpmc_cardpaymentsbymerchantcategory.csv")
    return pd.DataFrame(
        {
            "reporting_period": frame["REPORTINGPERIOD"],
            "terminal_location": frame["TRMNL_LCTN_DESC"].map(TERMINAL_MAP),
            "remote_channel": frame["RMT_INTTN_DESC"].map(REMOTE_MAP),
            "merchant_code": frame["MRCHNT_CTGRY_CD"].astype(str).str.zfill(4),
            "merchant_name": frame["MRCHNT_CTGRY_CD_DESC"],
            "unit_measure": frame["UNIT_MEASURE"],
            "observation": pd.to_numeric(frame["OBSERVATION"], errors="coerce"),
        }
    )


def load_card_issuance() -> pd.DataFrame:
    frame = read_csv("mpci_data.csv")
    return pd.DataFrame(
        {
            "reporting_period": frame["REPORTING_PERIOD"],
            "card_function": frame["CRD_FNCTN_DESC"],
            "observation": pd.to_numeric(frame["OBSERVATION_FREE"], errors="coerce"),
        }
    )


def load_payment_fraud() -> pd.DataFrame:
    frame = read_csv("hpay_powerbi.csv")
    return pd.DataFrame(
        {
            "reporting_period": frame["REPORTINGPERIOD"],
            "counterpart_area": frame["COUNT_AREA_DESC"].map(TERMINAL_MAP).fillna(frame["COUNT_AREA_DESC"]),
            "transaction_type": frame["TYP_TRNSCTN_DESC"],
            "role_code": frame["RL_TRNSCTN"].astype(str),
            "fraud_flag": frame["FRD_TYP_DESC"].map(FRAUD_MAP),
            "unit_measure": frame["UNIT_MEASURE"],
            "units": frame["UNITS"],
            "observation": pd.to_numeric(frame["OBSERVATION"], errors="coerce").where(frame["CONFIDENTIALITY_FLAG"] != "C"),
            "confidentiality_flag": frame["CONFIDENTIALITY_FLAG"],
        }
    )


def load_card_fraud_detail() -> pd.DataFrame:
    frames = [read_csv(f"hpcp_{year}_12_31.csv") for year in range(2022, 2026)]
    frame = pd.concat(frames, ignore_index=True)
    fraud_type = frame["FRD_TYP_DESC"].map(FRAUD_MAP).fillna(frame["FRD_TYP_DESC"])
    sca_status = frame["SCA_DESC"].map(
        {
            "Either strong customer authentication (SCA) or non-SCA used": "All",
            "Not allocated/unspecified": "All",
            "Strong customer authentication (SCA) used": "SCA",
            "SCA used": "SCA",
            "Non-strong customer authentication (non-SCA) used": "Non-SCA",
            "Non-SCA used": "Non-SCA",
        }
    )
    card_function = frame["CRD_FNCTN_DESC"].replace({"Not applicable": "All"})
    return pd.DataFrame(
        {
            "reporting_period": frame["REPORTINGPERIOD"],
            "counterpart_area": frame["COUNT_AREA_DESC"].map(TERMINAL_MAP).fillna(frame["COUNT_AREA_DESC"]),
            "terminal_location": frame["TRMNL_LCTN_DESC"].map(TERMINAL_MAP).fillna(frame["TRMNL_LCTN_DESC"]),
            "transaction_type": frame["TYP_TRNSCTN_DESC"].map(TXN_MAP).fillna(frame["TYP_TRNSCTN_DESC"]),
            "role_code": frame["RL_TRNSCTN"].astype(str),
            "initiation_channel": frame["INTTN_CHNNL_DESC"],
            "remote_channel": frame["RMT_INTTN_DESC"].map(REMOTE_MAP),
            "card_function": card_function,
            "sca_status": sca_status.fillna(frame["SCA_DESC"]),
            "fraud_type": fraud_type,
            "unit_measure": frame["UNIT_MEASURE"],
            "units": frame["UNITS"],
            "observation": pd.to_numeric(frame["OBSERVATION"], errors="coerce").where(frame["CONFIDENTIALITY_FLAG"] != "C"),
            "confidentiality_flag": frame["CONFIDENTIALITY_FLAG"],
        }
    )


def run_sql(connection: duckdb.DuckDBPyConnection, filename: str) -> None:
    connection.execute((SQL / filename).read_text(encoding="utf-8"))


def export_csv(connection: duckdb.DuckDBPyConnection, query: str, path: Path) -> pd.DataFrame:
    frame = connection.execute(query).df()
    frame.to_csv(path, index=False)
    return frame


def json_safe(value):
    if isinstance(value, float) and pd.isna(value):
        return None
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    TABLEAU.mkdir(parents=True, exist_ok=True)
    OUTPUTS.mkdir(parents=True, exist_ok=True)

    db_path = PROCESSED / "ireland_card_payments.duckdb"
    if db_path.exists():
        db_path.unlink()
    connection = duckdb.connect(str(db_path))
    connection.register("card_payments_raw", load_card_payments())
    connection.register("county_payments_raw", load_county_payments())
    connection.register("merchant_payments_raw", load_merchant_payments())
    connection.register("card_issuance_raw", load_card_issuance())
    connection.register("payment_fraud_raw", load_payment_fraud())
    connection.register("card_fraud_detail_raw", load_card_fraud_detail())
    run_sql(connection, "01_schema.sql")
    run_sql(connection, "02_clean.sql")
    run_sql(connection, "03_analysis.sql")

    monthly = export_csv(connection, "SELECT * FROM monthly_headline ORDER BY reporting_period", TABLEAU / "monthly_headline.csv")
    merchants = export_csv(
        connection,
        "SELECT * FROM merchant_latest ORDER BY spend_eur DESC",
        TABLEAU / "merchant_latest.csv",
    )
    counties = export_csv(
        connection,
        "SELECT * FROM county_latest ORDER BY spend_eur DESC",
        TABLEAU / "county_latest.csv",
    )
    fraud = export_csv(
        connection,
        "SELECT * FROM fraud_annual ORDER BY report_year, transaction_type, fraud_flag, unit_measure",
        TABLEAU / "fraud_annual.csv",
    )
    fraud_channel = export_csv(
        connection,
        "SELECT * FROM card_fraud_channel_annual ORDER BY report_year, remote_channel, fraud_type",
        TABLEAU / "card_fraud_channel_annual.csv",
    )
    fraud_sca = export_csv(
        connection,
        "SELECT * FROM card_fraud_sca_latest ORDER BY observation DESC",
        TABLEAU / "card_fraud_sca_latest.csv",
    )
    sectors = export_csv(
        connection,
        "SELECT * FROM merchant_sector_latest ORDER BY spend_eur DESC",
        TABLEAU / "merchant_sector_latest.csv",
    )
    cards = export_csv(
        connection,
        "SELECT * FROM card_issuance_clean ORDER BY reporting_period, card_function",
        TABLEAU / "card_issuance.csv",
    )
    subsectors = export_csv(
        connection,
        "SELECT * FROM merchant_subsector_latest ORDER BY spend_eur DESC",
        TABLEAU / "merchant_subsector_latest.csv",
    )
    county_contactless = export_csv(
        connection,
        "SELECT * FROM county_contactless_latest ORDER BY spend_eur DESC",
        TABLEAU / "county_contactless_latest.csv",
    )
    financial_services = export_csv(
        connection,
        "SELECT * FROM financial_services_monthly ORDER BY month_label, terminal_location",
        TABLEAU / "financial_services_monthly.csv",
    )
    fraud_rate = export_csv(
        connection,
        "SELECT * FROM card_fraud_rate_annual ORDER BY report_year",
        TABLEAU / "card_fraud_rate_annual.csv",
    )
    fraud_published = export_csv(
        connection,
        "SELECT * FROM payment_fraud_published_latest ORDER BY fraud_eur DESC",
        TABLEAU / "payment_fraud_published_latest.csv",
    )
    fraud_function = export_csv(
        connection,
        "SELECT * FROM card_fraud_function_latest ORDER BY remote_channel, card_function, unit_measure",
        TABLEAU / "card_fraud_function_latest.csv",
    )
    fraud_sca_channel = export_csv(
        connection,
        "SELECT * FROM card_fraud_sca_channel_latest ORDER BY remote_channel, sca_status, unit_measure",
        TABLEAU / "card_fraud_sca_channel_latest.csv",
    )

    latest = monthly.iloc[-1]
    year_ago = monthly[monthly["month_label"] == "2025-10"].iloc[0]
    fraud_2025 = fraud[(fraud["report_year"] == 2025) & (fraud["unit_measure"] == "EUR")]
    card_fraud_2025 = fraud_2025[(fraud_2025["transaction_type"] == "Card payments") & (fraud_2025["fraud_flag"] == "Fraud")]
    card_total_2025 = fraud_2025[(fraud_2025["transaction_type"] == "Card payments") & (fraud_2025["fraud_flag"] == "Total")]
    ct_fraud_2025 = fraud_2025[(fraud_2025["transaction_type"] == "Credit transfers") & (fraud_2025["fraud_flag"] == "Fraud")]
    grocery = merchants[merchants["merchant_name"].str.contains("Grocery|Groceries|Supermarket", case=False, na=False)]
    domestic_finsvc = financial_services[financial_services["terminal_location"] == "Domestic"]
    finsvc_latest = domestic_finsvc[domestic_finsvc["month_label"] == "2026-10"].iloc[0]
    finsvc_year_ago = domestic_finsvc[domestic_finsvc["month_label"] == "2025-10"].iloc[0]
    findings = {
        "latest_month": str(latest["month_label"]),
        "card_spend_eur": float(latest["card_spend_eur"]),
        "card_spend_volume": float(latest["card_spend_volume"]),
        "card_spend_yoy_pct": float(latest["card_spend_eur"] / year_ago["card_spend_eur"] - 1),
        "domestic_spend_eur": float(latest["domestic_spend_eur"]),
        "domestic_online_eur": float(latest["domestic_online_eur"]),
        "domestic_pos_eur": float(latest["domestic_pos_eur"]),
        "overseas_spend_eur": float(latest["overseas_spend_eur"]),
        "cash_withdrawal_eur": float(latest["cash_withdrawal_eur"]),
        "top_merchants": merchants.head(8).to_dict(orient="records"),
        "top_counties": counties.head(8).to_dict(orient="records"),
        "grocery_like_merchants": grocery.head(10).to_dict(orient="records"),
        "card_fraud_2025_eur": None if card_fraud_2025.empty else float(card_fraud_2025.iloc[0]["observation"]),
        "card_total_2025_eur": None if card_total_2025.empty else float(card_total_2025.iloc[0]["observation"]),
        "credit_transfer_fraud_2025_eur": None if ct_fraud_2025.empty else float(ct_fraud_2025.iloc[0]["observation"]),
        "fraud_2025": fraud_2025.to_dict(orient="records"),
        "fraud_channel_latest": fraud_channel[fraud_channel["report_year"] == fraud_channel["report_year"].max()].to_dict(orient="records"),
        "fraud_sca_latest": fraud_sca.to_dict(orient="records"),
        "merchant_sectors_latest": sectors.to_dict(orient="records"),
        "merchant_subsectors_latest": subsectors.head(10).to_dict(orient="records"),
        "county_contactless_latest": county_contactless.head(10).to_dict(orient="records"),
        "domestic_financial_services_eur": float(finsvc_latest["spend_eur"]),
        "domestic_financial_services_yoy_pct": float(finsvc_latest["spend_eur"] / finsvc_year_ago["spend_eur"] - 1),
        "domestic_financial_services_yoy_eur": float(finsvc_latest["spend_eur"] - finsvc_year_ago["spend_eur"]),
        "card_fraud_rate_annual": fraud_rate.to_dict(orient="records"),
        "payment_fraud_published_latest": fraud_published.to_dict(orient="records"),
        "card_fraud_function_latest": fraud_function.to_dict(orient="records"),
        "card_fraud_sca_channel_latest": fraud_sca_channel.to_dict(orient="records"),
        "cards_latest": cards[cards["month_label"] == cards["month_label"].max()].to_dict(orient="records"),
        "validation": {
            "cbi_october_card_spend_eur": 9540000000,
            "card_spend_matches_headline": abs(float(latest["card_spend_eur"]) - 9541025532.48) < 1,
            "cbi_2025_card_fraud_eur": 51010000,
            "card_fraud_matches_headline": (
                False
                if card_fraud_2025.empty
                else abs(float(card_fraud_2025.iloc[0]["observation"]) - 51010000) < 20000
            ),
            "domestic_financial_services_matches_headline": abs(
                float(finsvc_year_ago["spend_eur"] - finsvc_latest["spend_eur"]) - 792180000
            )
            < 20000,
        },
    }
    (OUTPUTS / "findings.json").write_text(
        json.dumps(json_safe(findings), indent=2, default=str, allow_nan=False),
        encoding="utf-8",
    )
    print(json.dumps(findings["validation"], indent=2))
    print("latest spend", findings["card_spend_eur"], "fraud", findings["card_fraud_2025_eur"])
    connection.close()


if __name__ == "__main__":
    main()
