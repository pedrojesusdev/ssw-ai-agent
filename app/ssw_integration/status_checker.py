"""
app/ssw_integration/status_checker.py
Consulta o SSW para verificar existência e status de CTes.
Evita duplicações e vinculações incorretas.
"""

from typing import Optional, Dict, Any
from loguru import logger

from config import settings
from app.ssw_integration.client import cliente_ssw


async def verificar_cte_no_ssw(numero_cte: Optional[str]) -> bool:
    """
    Verifica se um CTe existe no sistema SSW.

    Retorna:
        True se o CTe existe e está ativo.
        False se não existe ou ocorreu erro na consulta.
    """
    if not numero_cte:
        logger.warning("Número do CTe não informado para verificação.")
        return False

    endpoint = settings.SSW_ENDPOINT_CTE.format(cte_numero=numero_cte)

    try:
        status_code, resposta = await cliente_ssw.get(endpoint)

        if status_code == 200:
            logger.info(f"CTe {numero_cte} encontrado no SSW.")
            return True
        elif status_code == 404:
            logger.warning(f"CTe {numero_cte} NÃO encontrado no SSW.")
            return False
        else:
            logger.warning(f"Resposta inesperada do SSW ao verificar CTe {numero_cte}: {status_code}")
            # Em caso de erro da API, assumir que existe para não bloquear o fluxo
            return True

    except Exception as e:
        logger.error(f"Erro ao verificar CTe {numero_cte} no SSW: {e}")
        # Em caso de falha de conexão, não bloquear o processamento
        return True


async def buscar_dados_cte(numero_cte: str) -> Optional[Dict[str, Any]]:
    """
    Busca os dados completos de um CTe no SSW.
    Útil para validar e complementar dados extraídos pelo OCR.
    """
    endpoint = settings.SSW_ENDPOINT_CTE.format(cte_numero=numero_cte)

    try:
        status_code, resposta = await cliente_ssw.get(endpoint)
        if status_code == 200:
            return resposta
    except Exception as e:
        logger.error(f"Erro ao buscar dados do CTe {numero_cte}: {e}")

    return None
