"""
app/middleware.py
Middleware de autenticação Bearer Token e rate limiting.
Registra todas as requisições com timestamp no log.
"""

import time
from collections import defaultdict
from typing import Dict, List

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from loguru import logger

from config import settings


# Armazenamento em memória para rate limiting (por IP)
_contagem_requisicoes: Dict[str, List[float]] = defaultdict(list)

# Rotas públicas que não exigem autenticação nem rate limiting
ROTAS_PUBLICAS = {"/", "/health", "/docs", "/redoc", "/openapi.json"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Limita o número de requisições por IP.
    Padrão: 100 requisições por minuto (configurável via .env).
    """

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ROTAS_PUBLICAS:
            return await call_next(request)

        ip = request.client.host if request.client else "unknown"
        agora = time.time()
        janela = settings.RATE_LIMIT_JANELA_SEGUNDOS
        maximo = settings.RATE_LIMIT_REQUISICOES

        # Limpar requisições fora da janela de tempo
        _contagem_requisicoes[ip] = [
            t for t in _contagem_requisicoes[ip] if agora - t < janela
        ]

        if len(_contagem_requisicoes[ip]) >= maximo:
            logger.warning(f"Rate limit atingido para IP: {ip}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "erro": "Limite de requisições atingido.",
                    "limite": maximo,
                    "janela_segundos": janela,
                    "tente_novamente_em": janela,
                },
            )

        _contagem_requisicoes[ip].append(agora)

        inicio = time.time()
        response = await call_next(request)
        duracao_ms = int((time.time() - inicio) * 1000)

        logger.info(
            f"{request.method} {request.url.path} | "
            f"IP: {ip} | Status: {response.status_code} | {duracao_ms}ms"
        )

        return response


def verificar_token(request: Request) -> bool:
    """
    Valida o token Bearer da requisição.
    Retorna True se válido, lança HTTPException se inválido.

    NOTA: Em produção, substitua por validação JWT completa com python-jose.
    """
    auth = request.headers.get("Authorization", "")

    if not auth.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação ausente. Use: Authorization: Bearer <token>",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth.split(" ", 1)[1]  # split com maxsplit=1 para tokens que contenham espaços

    if token != settings.SECRET_KEY:
        logger.warning(f"Token inválido recebido de {request.client.host if request.client else 'IP desconhecido'}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return True
