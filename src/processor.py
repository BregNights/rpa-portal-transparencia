"""Extracts the remuneration CSV from the downloaded ZIP and produces a summary."""

import zipfile
from pathlib import Path

import pandas as pd

from src.logger_config import setup_logger

logger = setup_logger()

# Column names used by the portal (semicolon-separated, latin-1 encoded).
# The portal may rename columns between releases; we try alternatives.
# Column names as published by the portal (latin-1 decoded to Unicode).
REMUNERATION_COLUMNS = [
    "REMUNERAÇÃO BÁSICA BRUTA (R$)",   # current format (verified Jan/2024)
    "Remuneração Básica Bruta (R$)",
    "REMUNERAÇÃO BÁSICA BRUTA",
    "Remuneração Básica Bruta",
    "REMUNERACAO BASICA BRUTA (R$)",   # older releases without accents
]

NAME_COLUMNS = ["NOME", "Nome"]


def _find_remuneration_file(zf: zipfile.ZipFile) -> str:
    """Return the name of the remuneration entry inside the ZIP."""
    for name in zf.namelist():
        lower = name.lower()
        if "remuner" in lower and lower.endswith(".csv"):
            return name
    raise FileNotFoundError(
        "Nenhum arquivo de remuneração encontrado dentro do ZIP. "
        f"Arquivos disponíveis: {zf.namelist()}"
    )


def _pick_column(df: pd.DataFrame, candidates: list[str]) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise KeyError(
        f"Nenhuma das colunas esperadas foi encontrada. "
        f"Disponíveis: {list(df.columns)}"
    )


def _parse_brl(series: pd.Series) -> pd.Series:
    """Convert Brazilian-formatted numbers ('1.234,56') to float."""
    return (
        series.astype(str)
        .str.replace(r"\.", "", regex=True)
        .str.replace(",", ".", regex=False)
        .str.strip()
        .pipe(pd.to_numeric, errors="coerce")
    )


def extract_and_process(zip_path: Path, mes: int, ano: int, output_dir: str = "data") -> dict:
    """
    Extract CSV from ZIP, save it, compute summary, and return the summary dict.
    """
    logger.info(f"Extraindo arquivo ZIP: {zip_path}")

    with zipfile.ZipFile(zip_path) as zf:
        entry = _find_remuneration_file(zf)
        logger.info(f"Arquivo de remuneração encontrado: {entry}")

        with zf.open(entry) as fh:
            df = pd.read_csv(
                fh,
                sep=";",
                encoding="latin-1",
                dtype=str,
                low_memory=False,
            )

    logger.info(f"Linhas carregadas: {len(df):,}")

    rem_col = _pick_column(df, REMUNERATION_COLUMNS)
    name_col = _pick_column(df, NAME_COLUMNS)

    df["_remuneracao"] = _parse_brl(df[rem_col])
    df_valid = df.dropna(subset=["_remuneracao"])

    if df_valid.empty:
        raise ValueError("Nenhuma remuneração válida encontrada no arquivo.")

    total_servidores = len(df_valid)
    media = df_valid["_remuneracao"].mean()
    top10 = (
        df_valid.nlargest(10, "_remuneracao")[[name_col, "_remuneracao"]]
        .reset_index(drop=True)
    )
    top10.index += 1

    summary = {
        "competencia": f"{mes:02d}/{ano}",
        "total_servidores": total_servidores,
        "remuneracao_media": round(media, 2),
        "top10": top10.rename(columns={name_col: "nome", "_remuneracao": "remuneracao"}),
    }

    # Save CSV with a clean name
    csv_path = Path(output_dir) / f"servidores_{mes:02d}_{ano}.csv"
    df_valid[[name_col, rem_col]].to_csv(csv_path, index=False, encoding="utf-8")
    logger.info(f"CSV salvo em: {csv_path}")

    return summary


def print_summary(summary: dict) -> None:
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  RESUMO — Competência {summary['competencia']}")
    print(sep)
    print(f"  Total de servidores  : {summary['total_servidores']:>12,}")
    print(f"  Remuneração média    : R$ {summary['remuneracao_media']:>12,.2f}")
    print(f"\n  Top 10 maiores remunerações:")
    print(f"  {'#':<4} {'Nome':<50} {'Remuneração (R$)':>18}")
    print(f"  {'-'*4} {'-'*50} {'-'*18}")
    for i, row in summary["top10"].iterrows():
        print(f"  {i:<4} {str(row['nome']):<50} {row['remuneracao']:>18,.2f}")
    print(sep + "\n")
