"""Downloads server remuneration data from Portal da Transparência bulk-data endpoint."""

import time
from pathlib import Path

import requests

from src.logger_config import setup_logger

logger = setup_logger()

BASE_URL = "https://portaldatransparencia.gov.br/download-de-dados/servidores/"
PORTAL_PAGE = "https://portaldatransparencia.gov.br/download-de-dados/servidores"
TIMEOUT = 180  # seconds — files are ~80 MB
MAX_RETRIES = 3
BACKOFF_BASE = 5  # seconds

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    "Referer": PORTAL_PAGE,
}

# The portal splits data by origin system; SIAPE covers the vast majority of
# federal civil servants.  Fallback to BACEN for Banco Central employees.
ORIGENS = ["Servidores_SIAPE", "Servidores_BACEN"]


def _build_url(mes: int, ano: int, origem: str) -> str:
    competencia = f"{ano}{mes:02d}"
    return f"{BASE_URL}{competencia}_{origem}"


def _make_session() -> requests.Session:
    """Return a session pre-seeded with portal cookies (required by AWS WAF)."""
    session = requests.Session()
    session.headers.update(HEADERS)
    try:
        session.get(PORTAL_PAGE, timeout=30)
    except requests.exceptions.RequestException:
        pass  # proceed without cookies — may still work
    return session


def download(mes: int, ano: int, dest_dir: str = "data", origem: str = "Servidores_SIAPE") -> Path:
    """
    Download the ZIP archive for the given month/year/origem and return its local path.

    Args:
        mes:      Month (1–12).
        ano:      Year (e.g. 2024).
        dest_dir: Directory to save the downloaded file.
        origem:   Data source name as published by the portal (default: Servidores_SIAPE).
    """
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = dest / f"servidores_{mes:02d}_{ano}.zip"

    if zip_path.exists():
        logger.info(f"Arquivo já existe localmente: {zip_path} — pulando download.")
        return zip_path

    url = _build_url(mes, ano, origem)
    logger.info(f"Iniciando download: {url}")
    session = _make_session()

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with session.get(url, stream=True, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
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
                    f"Arquivo não encontrado no portal para {mes:02d}/{ano} / {origem}. "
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
