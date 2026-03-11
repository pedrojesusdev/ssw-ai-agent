"""
app/storage/file_manager.py
Gerencia o armazenamento de imagens originais e processadas.
Nomenclatura padronizada, retenção de dados (LGPD) e limpeza automática.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from loguru import logger

from config import settings


def _gerar_nome_arquivo(job_id: str, tipo: str) -> str:
    """
    Gera nome de arquivo padronizado.
    Formato: YYYYMMDD_HHMMSS_{job_id[:8]}_{tipo}.jpg
    """
    agora = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{agora}_{job_id[:8]}_{tipo}.jpg"


def salvar_imagem(dados: bytes, job_id: str, tipo: str = "original") -> str:
    """
    Salva imagem em disco.

    Tipos:
        'original'    → DIR_UPLOAD_TEMP
        'processada'  → DIR_IMAGENS_PROCESSADAS
        'rejeitada'   → DIR_IMAGENS_REJEITADAS

    Retorna o caminho completo do arquivo salvo.
    """
    diretorios = {
        "original": settings.DIR_UPLOAD_TEMP,
        "processada": settings.DIR_IMAGENS_PROCESSADAS,
        "rejeitada": settings.DIR_IMAGENS_REJEITADAS,
    }
    diretorio = diretorios.get(tipo, settings.DIR_UPLOAD_TEMP)
    os.makedirs(diretorio, exist_ok=True)

    nome_arquivo = _gerar_nome_arquivo(job_id, tipo)
    caminho = os.path.join(diretorio, nome_arquivo)

    with open(caminho, "wb") as f:
        f.write(dados)

    logger.debug(f"Imagem salva: {caminho} ({len(dados) / 1024:.1f}KB)")
    return caminho


def carregar_imagem(caminho: str) -> Optional[bytes]:
    """Carrega imagem do disco como bytes."""
    try:
        with open(caminho, "rb") as f:
            return f.read()
    except FileNotFoundError:
        logger.warning(f"Arquivo não encontrado: {caminho}")
        return None


def limpar_imagens_antigas():
    """
    Remove imagens com mais de RETENCAO_IMAGENS_DIAS dias.
    Deve ser executado diariamente via cron ou scheduler.
    Conformidade com LGPD.
    """
    limite = datetime.now() - timedelta(days=settings.RETENCAO_IMAGENS_DIAS)
    total_removidos = 0

    for diretorio in [
        settings.DIR_UPLOAD_TEMP,
        settings.DIR_IMAGENS_PROCESSADAS,
        settings.DIR_IMAGENS_REJEITADAS,
    ]:
        if not os.path.exists(diretorio):
            continue

        for arquivo in Path(diretorio).iterdir():
            if arquivo.is_file():
                modificado = datetime.fromtimestamp(arquivo.stat().st_mtime)
                if modificado < limite:
                    try:
                        arquivo.unlink()
                        total_removidos += 1
                    except OSError as e:
                        logger.warning(f"Não foi possível remover {arquivo}: {e}")

    if total_removidos > 0:
        logger.info(
            f"Limpeza LGPD: {total_removidos} arquivos removidos "
            f"(>{settings.RETENCAO_IMAGENS_DIAS} dias)"
        )
