"""Unit tests for src/downloader.py."""

import pytest
import requests

from src.downloader import _build_url, download


def test_build_url_format():
    assert _build_url(1, 2024) == (
        "https://portaldatransparencia.gov.br/download-de-dados/servidores/202401_Servidores.zip"
    )


def test_build_url_zero_pads_month():
    assert _build_url(3, 2023).endswith("202303_Servidores.zip")


def test_download_uses_cached_file(tmp_path, mocker):
    """If the ZIP already exists locally, skip the HTTP request."""
    zip_file = tmp_path / "servidores_01_2024.zip"
    zip_file.write_bytes(b"fake")

    mock_get = mocker.patch("src.downloader.requests.get")
    result = download(1, 2024, dest_dir=str(tmp_path))

    assert result == zip_file
    mock_get.assert_not_called()


def test_download_raises_on_404(tmp_path, mocker):
    """A 404 from the server raises FileNotFoundError immediately (no retry)."""
    mock_resp = mocker.MagicMock()
    mock_resp.status_code = 404
    http_err = requests.exceptions.HTTPError(response=mock_resp)
    mock_resp.raise_for_status.side_effect = http_err

    mocker.patch("src.downloader.requests.get").__enter__ = lambda s: mock_resp
    mocker.patch("src.downloader.requests.get").return_value.__enter__ = lambda s: mock_resp
    mocker.patch("src.downloader.requests.get").return_value.__exit__ = mocker.MagicMock(
        return_value=False
    )

    ctx = mocker.MagicMock()
    ctx.__enter__ = mocker.MagicMock(return_value=mock_resp)
    ctx.__exit__ = mocker.MagicMock(return_value=False)
    mocker.patch("src.downloader.requests.get", return_value=ctx)

    with pytest.raises(FileNotFoundError):
        download(99, 2000, dest_dir=str(tmp_path))


def test_download_retries_on_connection_error(tmp_path, mocker):
    """Connection errors trigger retries up to MAX_RETRIES."""
    mocker.patch("src.downloader.time.sleep")
    mocker.patch(
        "src.downloader.requests.get",
        side_effect=requests.exceptions.ConnectionError("unreachable"),
    )

    with pytest.raises(RuntimeError, match="tentativas"):
        download(1, 2024, dest_dir=str(tmp_path))


def test_download_retries_on_timeout(tmp_path, mocker):
    mocker.patch("src.downloader.time.sleep")
    mocker.patch(
        "src.downloader.requests.get",
        side_effect=requests.exceptions.Timeout("timed out"),
    )

    with pytest.raises(RuntimeError, match="tentativas"):
        download(1, 2024, dest_dir=str(tmp_path))
