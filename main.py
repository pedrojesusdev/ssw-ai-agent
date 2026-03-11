#main.py
#Ponto de entrada do Agente de IA SSW.
#Inicializa o servidor FastAPI, registra rotas e configura startup/shutdown.

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from config import settings, criar_diretorios
from app.routes import router
from app.middleware import RateLimitMiddleware
from app.storage.db_logger import inicializar_banco


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Executado no startup e shutdown da aplicação."""
    # Startup
    logger.info("=" * 60)
    logger.info(f"  {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info("=" * 60)

    criar_diretorios()
    logger.info("Diretórios verificados/criados.")

    await inicializar_banco()
    logger.info("Banco de dados inicializado.")

    logger.info(f"SSW API URL: {settings.SSW_BASE_URL}")
    logger.info("Agente pronto para receber imagens.")

    yield  # Aplicação rodando

    # Shutdown
    logger.info("Agente SSW encerrado.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Agente de IA para correção automática de imagens e integração com o SSW Sistema de Transporte.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Middlewares
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em produção, restrinja aos IPs do SSW
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)

# Rotas
app.include_router(router, prefix="/api/v1")


@app.get("/", tags=["Health"])
async def root():
    return {
        "sistema": settings.APP_NAME,
        "versao": settings.APP_VERSION,
        "status": "online",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "versao": settings.APP_VERSION}


@app.exception_handler(Exception)
async def handler_erro_geral(request, exc):
    logger.error(f"Erro não tratado: {exc}")
    return JSONResponse(
        status_code=500,
        content={"erro": "Erro interno do servidor. Verifique os logs."},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info",
    )
