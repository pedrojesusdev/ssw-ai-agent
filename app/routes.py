"""
app/routes.py
Define todos os endpoints REST do Agente de IA SSW.

Endpoints disponíveis:
  POST /api/v1/processar-imagem  — Recebe imagem e processa
  GET  /api/v1/status/{job_id}   — Consulta status de um job
  GET  /api/v1/historico         — Lista processamentos anteriores
  GET  /api/v1/estatisticas      — Resumo de desempenho do agente
"""

import uuid
import time
from typing import Optional

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query, Request
from fastapi import status as http_status
from loguru import logger

from config import settings
from app.schemas import RespostaProcessamento, StatusJob, RespostaHistorico, StatusProcessamento
from app.agent import AgentSSW
from app.middleware import verificar_token
from app.storage.db_logger import (
    buscar_job,
    listar_historico,
    buscar_estatisticas,
)

router = APIRouter()
agente = AgentSSW()


# POST /processar-imagem
@router.post(
    "/processar-imagem",
    response_model=RespostaProcessamento,
    status_code=http_status.HTTP_200_OK,
    summary="Processa uma imagem do app mobile SSW",
    description=(
        "Recebe uma imagem (JPG/PNG/WEBP), corrige automaticamente, "
        "extrai dados via OCR e envia ao SSW vinculando ao CTe correspondente."
    ),
    tags=["Processamento"],
)
async def processar_imagem(
    request: Request,
    imagem: UploadFile = File(..., description="Foto do documento (CTe, canhoto, NF)"),
    _: bool = Depends(verificar_token),
):
    # Validações básicas
    tipos_aceitos = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
    if imagem.content_type not in tipos_aceitos:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Formato não aceito: {imagem.content_type}. Use JPG, PNG ou WEBP.",
        )

    conteudo = await imagem.read()
    tamanho_mb = len(conteudo) / (1024 * 1024)

    if tamanho_mb > settings.IMAGEM_TAMANHO_MAX_MB:
        raise HTTPException(
            status_code=http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Imagem muito grande: {tamanho_mb:.1f}MB. Máximo: {settings.IMAGEM_TAMANHO_MAX_MB}MB.",
        )

    if len(conteudo) == 0:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Arquivo de imagem vazio.",
        )

    # Processamento
    job_id = str(uuid.uuid4())
    logger.info(f"[{job_id}] Nova imagem recebida: {imagem.filename} ({tamanho_mb:.2f}MB)")

    inicio = time.time()
    resultado = await agente.processar(job_id=job_id, dados_imagem=conteudo)
    resultado.tempo_processamento_ms = int((time.time() - inicio) * 1000)

    logger.info(
        f"[{job_id}] Concluído: status={resultado.status} | "
        f"score={resultado.imagem.score_qualidade} | "
        f"cte={resultado.dados_extraidos.numero_cte} | "
        f"{resultado.tempo_processamento_ms}ms"
    )

    return resultado


# GET /status/{job_id}
@router.get(
    "/status/{job_id}",
    response_model=StatusJob,
    summary="Consulta o status de um processamento",
    tags=["Processamento"],
)
async def consultar_status(
    job_id: str,
    _: bool = Depends(verificar_token),
):
    job = await buscar_job(job_id)
    if not job:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Job não encontrado: {job_id}",
        )
    return job


# GET /historico
@router.get(
    "/historico",
    response_model=RespostaHistorico,
    summary="Lista histórico de processamentos",
    tags=["Histórico"],
)
async def listar(
    pagina: int = Query(1, ge=1, description="Número da página"),
    por_pagina: int = Query(20, ge=1, le=100, description="Itens por página"),
    status_filtro: Optional[StatusProcessamento] = Query(None, description="Filtrar por status"),
    _: bool = Depends(verificar_token),
):
    return await listar_historico(pagina=pagina, por_pagina=por_pagina, status_filtro=status_filtro)


# GET /estatisticas
@router.get(
    "/estatisticas",
    summary="Resumo de desempenho do agente",
    tags=["Histórico"],
)
async def estatisticas(_: bool = Depends(verificar_token)):
    return await buscar_estatisticas()
