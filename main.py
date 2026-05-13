"""
RPA — Portal da Transparência: Remunerações de Servidores
Uso:
    python main.py --mes 1 --ano 2024
"""

import argparse
import sys
from datetime import date

from src.downloader import ORIGENS, download
from src.logger_config import setup_logger
from src.processor import extract_and_process, print_summary

logger = setup_logger()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Baixa e resume remunerações de servidores do Portal da Transparência."
    )
    parser.add_argument(
        "--mes",
        type=int,
        required=True,
        choices=range(1, 13),
        metavar="MES",
        help="Mês da competência (1–12)",
    )
    parser.add_argument(
        "--ano",
        type=int,
        required=True,
        help="Ano da competência (ex.: 2024)",
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Diretório para salvar arquivos baixados (padrão: data/)",
    )
    parser.add_argument(
        "--origem",
        default="Servidores_SIAPE",
        choices=ORIGENS,
        help="Origem dos dados no portal (padrão: Servidores_SIAPE)",
    )
    return parser.parse_args(argv)


def validate_args(mes: int, ano: int) -> None:
    today = date.today()
    if ano < 2013 or ano > today.year:
        raise ValueError(f"Ano inválido: {ano}. Use um valor entre 2013 e {today.year}.")
    if ano == today.year and mes > today.month:
        raise ValueError(
            f"Competência {mes:02d}/{ano} ainda não disponível (data atual: {today})."
        )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        validate_args(args.mes, args.ano)
    except ValueError as exc:
        logger.error(str(exc))
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    logger.info(f"Iniciando robô — competência {args.mes:02d}/{args.ano}")

    try:
        zip_path = download(args.mes, args.ano, dest_dir=args.data_dir, origem=args.origem)
        summary = extract_and_process(zip_path, args.mes, args.ano, output_dir=args.data_dir)
        print_summary(summary)
        logger.info("Robô finalizado com sucesso.")
        return 0
    except FileNotFoundError as exc:
        logger.error(str(exc))
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        logger.error(str(exc))
        print(f"Erro de execução: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        logger.exception(f"Erro inesperado: {exc}")
        print(f"Erro inesperado: {exc}", file=sys.stderr)
        return 99


if __name__ == "__main__":
    sys.exit(main())
