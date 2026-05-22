from __future__ import annotations

from io import BytesIO
from typing import BinaryIO

import pandas as pd

from rgm.mpg import normalize_mpg, parse_mpg


MARKET_FORMAT = "MARKET"


def clean_label(value: object) -> str:
    text = str(value or "").strip()
    if not text or text.lower() == "nan":
        return "Unassigned"
    if text.isupper() and len(text) <= 4:
        return text
    return text.title()


def clean_money(series: pd.Series) -> pd.Series:
    return (
        series.astype(str)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
        .replace({"": None, "nan": None, "None": None})
        .pipe(pd.to_numeric, errors="coerce")
    )


def read_excel_sheet(file: BinaryIO | BytesIO, sheet_name: str, header: int = 0) -> pd.DataFrame:
    return pd.read_excel(file, sheet_name=sheet_name, header=header, engine="openpyxl")


def load_pos_file(file: BinaryIO | BytesIO, source_name: str | None = None) -> pd.DataFrame:
    df = read_excel_sheet(file, "TDL - POS Sales")
    df.columns = [str(col).strip() for col in df.columns]

    required = [
        "Week #",
        "Month",
        "Customer",
        "Format",
        "Banner",
        "TPM_PACKSIZE_DESC",
        "TPM_BRAND_DESC",
        "Dollars 2026",
        "Units 2026",
        "Dollars 2025",
        "Units 2025",
    ]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"POS file is missing required columns: {', '.join(missing)}")

    df = df.copy()
    df["mpg_code"] = df["TPM_PACKSIZE_DESC"].map(normalize_mpg)
    df["retailer_name"] = df["Customer"].map(clean_label)
    df["division_name"] = df["Format"].map(clean_label)
    df["banner_name"] = df["Banner"].map(clean_label)
    df["source_file"] = source_name or "Uploaded POS"
    df["Dollars 2026"] = clean_money(df["Dollars 2026"])
    df["Dollars 2025"] = clean_money(df["Dollars 2025"])
    df["Units 2026"] = pd.to_numeric(df["Units 2026"], errors="coerce").fillna(0)
    df["Units 2025"] = pd.to_numeric(df["Units 2025"], errors="coerce").fillna(0)

    grouped = (
        df.groupby(
            [
                "Week #",
                "Month",
                "Customer",
                "Format",
                "Banner",
                "retailer_name",
                "division_name",
                "banner_name",
                "mpg_code",
                "TPM_BRAND_DESC",
            ],
            dropna=False,
        )
        .agg(
            dollars_2026=("Dollars 2026", "sum"),
            units_2026=("Units 2026", "sum"),
            dollars_2025=("Dollars 2025", "sum"),
            units_2025=("Units 2025", "sum"),
            source_files=("source_file", lambda values: ", ".join(sorted(set(values)))),
        )
        .reset_index()
    )
    grouped["avg_price_2026"] = grouped["dollars_2026"] / grouped["units_2026"].replace({0: pd.NA})
    grouped["avg_price_2025"] = grouped["dollars_2025"] / grouped["units_2025"].replace({0: pd.NA})
    return grouped


def load_pos_files(files: list[BinaryIO | BytesIO]) -> pd.DataFrame:
    frames = []
    for file in files:
        source_name = getattr(file, "name", None)
        frames.append(load_pos_file(file, source_name))
    if not frames:
        return pd.DataFrame()
    combined = pd.concat(frames, ignore_index=True)
    grouped = (
        combined.groupby(
            [
                "Week #",
                "Month",
                "Customer",
                "Format",
                "Banner",
                "retailer_name",
                "division_name",
                "banner_name",
                "mpg_code",
                "TPM_BRAND_DESC",
            ],
            dropna=False,
        )
        .agg(
            dollars_2026=("dollars_2026", "sum"),
            units_2026=("units_2026", "sum"),
            dollars_2025=("dollars_2025", "sum"),
            units_2025=("units_2025", "sum"),
            source_files=("source_files", lambda values: ", ".join(sorted(set(", ".join(values).split(", "))))),
        )
        .reset_index()
    )
    grouped["avg_price_2026"] = grouped["dollars_2026"] / grouped["units_2026"].replace({0: pd.NA})
    grouped["avg_price_2025"] = grouped["dollars_2025"] / grouped["units_2025"].replace({0: pd.NA})
    return grouped


def load_market_pos(file: BinaryIO | BytesIO) -> pd.DataFrame:
    pos = load_pos_file(file, getattr(file, "name", None))
    return pos[pos["division_name"].astype(str).str.upper().str.strip() == MARKET_FORMAT].copy()


def pos_to_year_view(pos: pd.DataFrame) -> pd.DataFrame:
    id_cols = [
        "Week #",
        "Month",
        "Customer",
        "Format",
        "Banner",
        "retailer_name",
        "division_name",
        "banner_name",
        "mpg_code",
        "TPM_BRAND_DESC",
    ]
    frames = []
    for year in [2026, 2025]:
        frame = pos[id_cols].copy()
        frame["year"] = year
        frame["dollars"] = pos[f"dollars_{year}"]
        frame["units"] = pos[f"units_{year}"]
        frame["avg_price"] = pos[f"avg_price_{year}"]
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def filter_pos_year(pos: pd.DataFrame, year: int) -> pd.DataFrame:
    filtered = pos.copy()
    filtered["dollars_selected"] = filtered[f"dollars_{year}"]
    filtered["units_selected"] = filtered[f"units_{year}"]
    filtered["avg_price_selected"] = filtered[f"avg_price_{year}"]
    filtered["dollars_active"] = filtered["dollars_selected"]
    filtered["units_active"] = filtered["units_selected"]
    filtered["avg_price_active"] = filtered["avg_price_selected"]
    return filtered


def load_costs_by_mpg(file: BinaryIO | BytesIO) -> pd.DataFrame:
    df = read_excel_sheet(file, "Final Blended Costs", header=4)
    df.columns = [str(col).strip() for col in df.columns]
    mpg_col = next((col for col in df.columns if col.upper() == "MPG"), None)
    if mpg_col is None:
        raise ValueError("Cost file could not find MPG column on Final Blended Costs.")

    df = df[df[mpg_col].notna()].copy()
    df["mpg_code"] = df[mpg_col].map(normalize_mpg)

    parsed = df["mpg_code"].map(parse_mpg)
    df["case_pack"] = parsed.map(lambda item: item.case_pack)
    df["consumer_size_text"] = parsed.map(lambda item: item.consumer_size_text)

    for col in df.columns:
        if "COST" in col.upper() or "PRICE" in col.upper() or "FREIGHT" in col.upper() or "FEES" in col.upper():
            df[col] = clean_money(df[col])

    return df


def load_price_list(file: BinaryIO | BytesIO) -> pd.DataFrame:
    df = read_excel_sheet(file, "LPI2 Plan", header=1)
    df.columns = [str(col).strip() for col in df.columns]
    if "Promoted Group" in df.columns:
        df["mpg_code"] = df["Promoted Group"].map(normalize_mpg)

    money_cols = [
        "Sch 3 List Price",
        "OI",
        "Customer List Price",
        "Warehouse Allowance",
        "VIP Cost Unification",
        "Strategic Acceleration",
        "Program 4 ($)",
        "Net Price",
        "In Store Rebate",
        "In Store Net Price",
        "Inside Rebate",
    ]
    for col in money_cols:
        if col in df.columns:
            df[col] = clean_money(df[col])

    return df[df.get("Sch 3 Item Number", pd.Series(dtype=object)).notna()].copy()
