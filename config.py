#config.py
#Centraliza todas as configurações do Agente de IA SSW.
#Lê variáveis de ambiente do arquivo .env automaticamente.

import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    # Servidor
    APP_NAME: str = "Agente IA SSW — Correção de Imagens"
    APP_VERSION: str = "1.0.0"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    SECRET_KEY: str = Field(default="troque-esta-chave-em-producao-123456", min_length=24)

    # API SSW
    SSW_BASE_URL: str = Field(default="https://api.ssw.inf.br")
    SSW_API_TOKEN: str = Field(default="SEU_TOKEN_SSW_AQUI", min_length=10)
    SSW_TIMEOUT_SECONDS: int = Field(default=30, ge=1)
    SSW_MAX_RETRIES: int = Field(default=3, ge=0, le=10)
    SSW_ENDPOINT_DOCUMENTO: str = "/v1/documento/imagem"
    SSW_ENDPOINT_CTE: str = "/v1/cte/{cte_numero}"

    # Processamento de Imagem
    IMAGEM_SCORE_MINIMO: int = Field(default=65, ge=0, le=100)  # Score mínimo para aceitar imagem (0-100)
    IMAGEM_LARGURA_MINIMA: int = 800       # Pixels
    IMAGEM_ALTURA_MINIMA: int = 600        # Pixels
    IMAGEM_LARGURA_ALVO: int = 1600        # Redimensionamento alvo
    IMAGEM_ALTURA_ALVO: int = 1200
    IMAGEM_QUALIDADE_JPEG: int = Field(default=92, ge=1, le=100)  # Qualidade de compressão JPEG (1-100)
    IMAGEM_TAMANHO_MAX_MB: float = Field(default=10.0, gt=0)  # Tamanho máximo de upload em MB

    # OCR
    OCR_IDIOMAS: list[str] = ["pt", "en"]
    OCR_CONFIANCA_MINIMA: float = Field(default=0.80, ge=0, le=1)  # 80% de confiança mínima por campo
    TESSERACT_CMD: str = "/usr/bin/tesseract"
    TESSERACT_LANG: str = "por+eng"

    # Diretórios
    DIR_UPLOAD_TEMP: str = str(BASE_DIR / "tmp" / "uploads")
    DIR_IMAGENS_PROCESSADAS: str = str(BASE_DIR / "tmp" / "processadas")
    DIR_IMAGENS_REJEITADAS: str = str(BASE_DIR / "tmp" / "rejeitadas")
    DIR_LOGS: str = str(BASE_DIR / "logs")

    # Banco de dados
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR}/data/ssw_agent.db"

    # Redis / Fila
    REDIS_URL: str = "redis://localhost:6379/0"
    FILA_NOME: str = "imagens_ssw"

    # Rate Limiting
    RATE_LIMIT_REQUISICOES: int = Field(default=100, ge=1)
    RATE_LIMIT_JANELA_SEGUNDOS: int = Field(default=60, ge=1)

    # Retenção de dados (LGPD)
    RETENCAO_IMAGENS_DIAS: int = Field(default=90, ge=1)
    RETENCAO_LOGS_DIAS: int = Field(default=365, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


settings = Settings()


def criar_diretorios():
    """Garante que todos os diretórios necessários existam."""
    dirs = [
        settings.DIR_UPLOAD_TEMP,
        settings.DIR_IMAGENS_PROCESSADAS,
        settings.DIR_IMAGENS_REJEITADAS,
        settings.DIR_LOGS,
        str(BASE_DIR / "data"),
    ]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
