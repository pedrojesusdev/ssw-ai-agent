"""
app/ssw_integration/client.py
Cliente HTTP para comunicação com a API SSW Sistema de Transporte.
Gerencia autenticação, retries automáticos e logging de chamadas.
"""

import httpx
from typing import Optional, Dict, Any, Tuple
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings


class ClienteSSW:
    """
    Cliente HTTP para a API SSW.
    Usa httpx com suporte assíncrono e retry automático em falhas transitórias.
    """

    def __init__(self):
        self.base_url = settings.SSW_BASE_URL.rstrip("/")
        self.token = settings.SSW_API_TOKEN
        self.timeout = settings.SSW_TIMEOUT_SECONDS

    def _headers(self) -> Dict[str, str]:
        """Cabeçalhos padrão para todas as requisições."""
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"Agente-IA-SSW/1.0",
        }

    def _headers_multipart(self) -> Dict[str, str]:
        """Cabeçalhos para upload de arquivos."""
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": f"Agente-IA-SSW/1.0",
        }

    @retry(
        stop=stop_after_attempt(settings.SSW_MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
    )
    async def get(self, endpoint: str, params: Optional[Dict] = None) -> Tuple[int, Dict]:
        """
        Realiza GET na API SSW com retry automático.
        Retorna (status_code, corpo_da_resposta).
        """
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"SSW GET: {url}")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(url, headers=self._headers(), params=params)
                self._log_resposta(response)
                return response.status_code, self._parse_resposta(response)
            except httpx.TimeoutException:
                logger.error(f"Timeout na chamada SSW: GET {url}")
                raise
            except httpx.ConnectError:
                logger.error(f"Erro de conexão com SSW: {url}")
                raise

    @retry(
        stop=stop_after_attempt(settings.SSW_MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
    )
    async def post_json(self, endpoint: str, dados: Dict) -> Tuple[int, Dict]:
        """Realiza POST JSON na API SSW."""
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"SSW POST JSON: {url}")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, headers=self._headers(), json=dados)
            self._log_resposta(response)
            return response.status_code, self._parse_resposta(response)

    @retry(
        stop=stop_after_attempt(settings.SSW_MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
    )
    async def post_multipart(self, endpoint: str, campos: Dict, arquivo: bytes, nome_arquivo: str) -> Tuple[int, Dict]:
        """Realiza POST multipart/form-data para envio de imagem."""
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"SSW POST Multipart: {url} | arquivo={nome_arquivo} ({len(arquivo)/1024:.1f}KB)")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            files = {"imagem": (nome_arquivo, arquivo, "image/jpeg")}
            response = await client.post(
                url,
                headers=self._headers_multipart(),
                data=campos,
                files=files,
            )
            self._log_resposta(response)
            return response.status_code, self._parse_resposta(response)

    def _parse_resposta(self, response: httpx.Response) -> Dict:
        """Tenta parsear resposta como JSON, senão retorna texto."""
        try:
            return response.json()
        except Exception:
            return {"texto": response.text, "status": response.status_code}

    def _log_resposta(self, response: httpx.Response):
        """Registra a chamada no log de integração SSW."""
        nivel = "INFO" if response.status_code < 400 else "WARNING"
        logger.log(
            nivel,
            f"SSW API | {response.request.method} {response.url} | "
            f"Status: {response.status_code} | {len(response.content)} bytes"
        )


# Instância singleton do cliente
cliente_ssw = ClienteSSW()
