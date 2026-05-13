"""Downloads server remuneration data from Portal da Transparência bulk-data endpoint."""

import time
from pathlib import Path

import requests

from src.logger_config import setup_logger

logger = setup_logger()

# The portal exposes pre-built ZIP archives for each competency month.
BASE_URL = "https://portaldatransparencia.gov.br/download-de-dados/servidores"
TIMEOUT = 120  # seconds
MAX_RETRIES = 3
BACKOFF_BASE = 5  # seconds


def _build_url(mes: int, ano: int) -> str:
    competencia = f"{ano}{mes:02d}"
    return f"{BASE_URL}/{competencia}_Servidores.zip"


def download(mes: int, ano: int, dest_dir: str = "data") -> Path:
    """Download the ZIP archive for the given month/year and return its local path."""
    url = _build_url(mes, ano)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = dest / f"servidores_{mes:02d}_{ano}.zip"

    if zip_path.exists():
        logger.info(f"Arquivo já existe localmente: {zip_path} — pulando download.")
        return zip_path

    logger.info(f"Iniciando download: {url}")
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with requests.get(url, stream=True, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("Content-Length", 0))
                downloaded = 0
                with open(zip_path, "wb") as fh:
                    for chunk in resp.iter_content(chunk_size=1024 * 256):
                        fh.write(chunk)
                        downloaded += len(chunk)
                logger.info(
                    f"Download concluído: {zip_path} ({downloaded / 1_048_576:.1f} MB)"
                )
                return zip_path
        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "?"
            logger.error(f"Erro HTTP {status} ao baixar {url} (tentativa {attempt}/{MAX_RETRIES})")
            if status == 404:
                raise FileNotFoundError(
                    f"Arquivo não encontrado no portal para {mes:02d}/{ano}. "
                    "Verifique se a competência já foi publicada."
                ) from exc
            _wait(attempt)
        except requests.exceptions.ConnectionError as exc:
            logger.error(f"Falha de conexão (tentativa {attempt}/{MAX_RETRIES}): {exc}")
            _wait(attempt)
        except requests.exceptions.Timeout as exc:
            logger.error(f"Timeout (tentativa {attempt}/{MAX_RETRIES}): {exc}")
            _wait(attempt)
        except requests.exceptions.RequestException as exc:
            logger.error(f"Erro inesperado (tentativa {attempt}/{MAX_RETRIES}): {exc}")
            _wait(attempt)

    zip_path.unlink(missing_ok=True)
    raise RuntimeError(
        f"Não foi possível baixar o arquivo após {MAX_RETRIES} tentativas. "
        "Verifique sua conexão ou tente novamente mais tarde."
    )


def _wait(attempt: int) -> None:
    delay = BACKOFF_BASE * attempt
    logger.info(f"Aguardando {delay}s antes da próxima tentativa…")
    time.sleep(delay)
