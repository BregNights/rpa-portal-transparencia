"""Unit tests for src/downloader.py."""

import pytest
import requests

from src.downloader import _build_url, download


def test_build_url_format():
    url = _build_url(1, 2024, "Servidores_SIAPE")
    assert url == (
        "https://portaldatransparencia.gov.br/download-de-dados/servidores/202401_Servidores_SIAPE"
    )


def test_build_url_zero_pads_month():
    assert _build_url(3, 2023, "Servidores_SIAPE").endswith("202303_Servidores_SIAPE")


def _mock_session(mocker, *, page_status=200, download_effect=None, download_status=200):
    """Return a mock requests.Session whose .get() can be controlled per call."""
    mock_session = mocker.MagicMock()

    page_resp = mocker.MagicMock()
    page_resp.status_code = page_status

    if download_effect is not None:
        mock_session.get.side_effect = [page_resp, download_effect]
    else:
        dl_ctx = mocker.MagicMock()
        dl_resp = mocker.MagicMock()
        dl_resp.status_code = download_status
        dl_resp.headers = {"Content-Length": "0"}
        dl_resp.iter_content.return_value = []
        if download_status != 200:
            http_err = requests.exceptions.HTTPError(response=mocker.MagicMock(status_code=download_status))
            dl_resp.raise_for_status.side_effect = http_err
        dl_ctx.__enter__ = mocker.MagicMock(return_value=dl_resp)
        dl_ctx.__exit__ = mocker.MagicMock(return_value=False)
        mock_session.get.side_effect = [page_resp, dl_ctx]

    mocker.patch("src.downloader.requests.Session", return_value=mock_session)
    return mock_session


def test_download_uses_cached_file(tmp_path, mocker):
    """If the ZIP already exists locally, skip the HTTP request."""
    zip_file = tmp_path / "servidores_01_2024.zip"
    zip_file.write_bytes(b"fake")

    mock_Session = mocker.patch("src.downloader.requests.Session")
    result = download(1, 2024, dest_dir=str(tmp_path))

    assert result == zip_file
    mock_Session.assert_not_called()


def test_download_raises_on_404(tmp_path, mocker):
    """A 404 from the server raises FileNotFoundError immediately (no retry)."""
    mock_session = mocker.MagicMock()

    page_resp = mocker.MagicMock()
    page_resp.status_code = 200

    dl_ctx = mocker.MagicMock()
    dl_resp = mocker.MagicMock()
    http_err = requests.exceptions.HTTPError(
        response=mocker.MagicMock(status_code=404)
    )
    dl_resp.raise_for_status.side_effect = http_err
    dl_ctx.__enter__ = mocker.MagicMock(return_value=dl_resp)
    dl_ctx.__exit__ = mocker.MagicMock(return_value=False)
    mock_session.get.side_effect = [page_resp, dl_ctx]

    mocker.patch("src.downloader.requests.Session", return_value=mock_session)

    with pytest.raises(FileNotFoundError):
        download(1, 2024, dest_dir=str(tmp_path))


def test_download_retries_on_connection_error(tmp_path, mocker):
    """Connection errors trigger retries up to MAX_RETRIES, then raise RuntimeError."""
    mocker.patch("src.downloader.time.sleep")

    mock_session = mocker.MagicMock()
    page_resp = mocker.MagicMock()
    page_resp.status_code = 200
    conn_err = requests.exceptions.ConnectionError("unreachable")
    mock_session.get.side_effect = [page_resp, conn_err, conn_err, conn_err]

    mocker.patch("src.downloader.requests.Session", return_value=mock_session)

    with pytest.raises(RuntimeError, match="tentativas"):
        download(1, 2024, dest_dir=str(tmp_path))


def test_download_retries_on_timeout(tmp_path, mocker):
    mocker.patch("src.downloader.time.sleep")

    mock_session = mocker.MagicMock()
    page_resp = mocker.MagicMock()
    page_resp.status_code = 200
    timeout_err = requests.exceptions.Timeout("timed out")
    mock_session.get.side_effect = [page_resp, timeout_err, timeout_err, timeout_err]

    mocker.patch("src.downloader.requests.Session", return_value=mock_session)

    with pytest.raises(RuntimeError, match="tentativas"):
        download(1, 2024, dest_dir=str(tmp_path))
