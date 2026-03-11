"""
app/ssw_integration/sender.py
Envia a imagem corrigida e os dados do CTe para a API SSW.
Suporta envio via JSON (base64) e multipart/form-data.
"""

import base64
from typing import Tuple, Optional
from loguru import logger

from config import settings
from app.schemas import DadosCTe, TipoDocumento
from app.ssw_integration.client import cliente_ssw


def _imagem_para_base64(imagem_bytes: bytes) -> str:
    """Converte bytes da imagem para string base64."""
    return base64.b64encode(imagem_bytes).decode("utf-8")


def _montar_payload_json(
    imagem_bytes: bytes,
    dados: DadosCTe,
    tipo_documento: TipoDocumento,
) -> dict:
    """
    Monta o payload JSON para envio à API SSW.
    Formato esperado pela maioria dos endpoints REST do SSW.
    """
    return {
        "numero_cte": dados.numero_cte,
        "chave_acesso": dados.chave_acesso,
        "tipo_documento": tipo_documento.value,
        "data_emissao": dados.data_emissao,
        "cnpj_remetente": dados.cnpj_remetente,
        "cnpj_destinatario": dados.cnpj_destinatario,
        "imagem_base64": _imagem_para_base64(imagem_bytes),
        "formato_imagem": "jpeg",
        "origem": "agente_ia_mobile",
    }


def _montar_campos_multipart(dados: DadosCTe, tipo_documento: TipoDocumento) -> dict:
    """Monta os campos de texto para envio multipart."""
    return {
        "numero_cte": dados.numero_cte or "",
        "chave_acesso": dados.chave_acesso or "",
        "tipo_documento": tipo_documento.value,
        "cnpj_remetente": dados.cnpj_remetente or "",
        "cnpj_destinatario": dados.cnpj_destinatario or "",
        "origem": "agente_ia_mobile",
    }


async def enviar_via_json(
    imagem_bytes: bytes,
    dados: DadosCTe,
    tipo_documento: TipoDocumento,
) -> Tuple[bool, str]:
    """Envia via POST JSON com imagem em base64."""
    payload = _montar_payload_json(imagem_bytes, dados, tipo_documento)
    status_code, resposta = await cliente_ssw.post_json(
        settings.SSW_ENDPOINT_DOCUMENTO, payload
    )

    if status_code in (200, 201):
        return True, f"Documento vinculado com sucesso. Protocolo: {resposta.get('protocolo', 'N/A')}"

    return False, f"SSW retornou status {status_code}: {resposta.get('mensagem', str(resposta))}"


async def enviar_via_multipart(
    imagem_bytes: bytes,
    dados: DadosCTe,
    tipo_documento: TipoDocumento,
) -> Tuple[bool, str]:
    """Envia via POST multipart/form-data."""
    campos = _montar_campos_multipart(dados, tipo_documento)
    nome_arquivo = f"cte_{dados.numero_cte or 'documento'}.jpg"

    status_code, resposta = await cliente_ssw.post_multipart(
        settings.SSW_ENDPOINT_DOCUMENTO,
        campos=campos,
        arquivo=imagem_bytes,
        nome_arquivo=nome_arquivo,
    )

    if status_code in (200, 201):
        return True, f"Imagem enviada com sucesso. Protocolo: {resposta.get('protocolo', 'N/A')}"

    return False, f"SSW retornou status {status_code}: {resposta.get('mensagem', str(resposta))}"


async def enviar_para_ssw(
    imagem_bytes: bytes,
    dados: DadosCTe,
    tipo_documento: TipoDocumento,
) -> Tuple[bool, str]:
    """
    Função principal de envio.
    Tenta JSON primeiro (mais comum nas APIs SSW modernas).
    Fallback para multipart se JSON falhar.
    """
    cte_id = dados.numero_cte or dados.chave_acesso or "desconhecido"
    logger.info(f"Enviando documento para SSW: CTe={cte_id} | tipo={tipo_documento.value}")

    # Tentativa 1: JSON com base64
    try:
        ok, mensagem = await enviar_via_json(imagem_bytes, dados, tipo_documento)
        if ok:
            logger.info(f"Envio SSW bem-sucedido (JSON): {mensagem}")
            return True, mensagem
        logger.warning(f"Envio JSON falhou: {mensagem}. Tentando multipart...")
    except Exception as e:
        logger.warning(f"Exceção no envio JSON: {e}. Tentando multipart...")

    # Tentativa 2: Multipart
    try:
        ok, mensagem = await enviar_via_multipart(imagem_bytes, dados, tipo_documento)
        if ok:
            logger.info(f"Envio SSW bem-sucedido (multipart): {mensagem}")
            return True, mensagem
        logger.error(f"Ambos os métodos de envio falharam: {mensagem}")
        return False, mensagem
    except Exception as e:
        erro = f"Falha crítica no envio para SSW: {str(e)}"
        logger.error(erro)
        return False, erro
