"""Unit tests for src/processor.py."""

import io
import zipfile

import pandas as pd
import pytest

from src.processor import _parse_brl, _pick_column, extract_and_process


def _make_zip(csv_content: str, entry_name: str = "202401_Remuneracao.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(entry_name, csv_content.encode("latin-1"))
    return buf.getvalue()


CSV_SIMPLE = (
    "NOME;REMUNERAÇÃO BÁSICA BRUTA (R$)\n"
    "ALICE;10.000,00\n"
    "BOB;8.500,50\n"
    "CAROL;15.300,75\n"
    "DIANA;5.000,00\n"
    "EVE;12.000,00\n"
    "FRANK;9.000,00\n"
    "GRACE;11.000,00\n"
    "HEIDI;7.500,00\n"
    "IVAN;6.000,00\n"
    "JUDY;4.500,00\n"
    "MALLORY;3.000,00\n"
)


def test_parse_brl_standard():
    s = pd.Series(["10.000,00", "1.234,56", "500,00"])
    result = _parse_brl(s)
    assert list(result) == pytest.approx([10000.0, 1234.56, 500.0])


def test_parse_brl_invalid_becomes_nan():
    s = pd.Series(["abc", "N/A", ""])
    result = _parse_brl(s)
    assert result.isna().all()


def test_pick_column_finds_first_match():
    df = pd.DataFrame({"NOME": [], "outro": []})
    assert _pick_column(df, ["NOME", "Nome"]) == "NOME"


def test_pick_column_raises_when_missing():
    df = pd.DataFrame({"x": []})
    with pytest.raises(KeyError):
        _pick_column(df, ["NOME", "Nome"])


def test_extract_and_process_summary(tmp_path):
    zip_bytes = _make_zip(CSV_SIMPLE)
    zip_path = tmp_path / "servidores_01_2024.zip"
    zip_path.write_bytes(zip_bytes)

    summary = extract_and_process(zip_path, mes=1, ano=2024, output_dir=str(tmp_path))

    assert summary["competencia"] == "01/2024"
    assert summary["total_servidores"] == 11
    assert summary["remuneracao_media"] == pytest.approx(
        (10000 + 8500.50 + 15300.75 + 5000 + 12000 + 9000 + 11000 + 7500 + 6000 + 4500 + 3000) / 11,
        rel=1e-3,
    )
    assert len(summary["top10"]) == 10
    assert summary["top10"].iloc[0]["nome"] == "CAROL"


def test_extract_and_process_saves_csv(tmp_path):
    zip_bytes = _make_zip(CSV_SIMPLE)
    zip_path = tmp_path / "servidores_01_2024.zip"
    zip_path.write_bytes(zip_bytes)

    extract_and_process(zip_path, mes=1, ano=2024, output_dir=str(tmp_path))

    csv_path = tmp_path / "servidores_01_2024.csv"
    assert csv_path.exists()
    df = pd.read_csv(csv_path)
    assert len(df) == 11


def test_extract_and_process_missing_remuneracao_file(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("algum_arquivo.csv", "a;b\n1;2\n")
    zip_path = tmp_path / "servidores_01_2024.zip"
    zip_path.write_bytes(buf.getvalue())

    with pytest.raises(FileNotFoundError, match="remuneração"):
        extract_and_process(zip_path, mes=1, ano=2024, output_dir=str(tmp_path))
