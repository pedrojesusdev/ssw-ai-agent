"""
app/storage/db_logger.py
Registra todos os processamentos no banco de dados SQLite.
Fornece histórico completo, estatísticas e rastreabilidade.
"""

import json
from datetime import datetime
from typing import Optional, List
from loguru import logger

from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, Float
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy import select, func

from config import settings
from app.schemas import (
    RespostaProcessamento, StatusJob, RespostaHistorico,
    ItemHistorico, StatusProcessamento, TipoDocumento,
)

Base = declarative_base()
engine = create_async_engine(settings.DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class RegistroProcessamento(Base):
    """Tabela de log de todos os processamentos."""
    __tablename__ = "processamentos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(36), unique=True, index=True, nullable=False)
    status = Column(String(20), nullable=False)
    tipo_documento = Column(String(30), default="desconhecido")
    numero_cte = Column(String(20), nullable=True, index=True)
    chave_acesso = Column(String(44), nullable=True)
    score_qualidade = Column(Integer, default=0)
    angulo_corrigido = Column(Float, default=0.0)
    recorte_aplicado = Column(Boolean, default=False)
    enviado_ssw = Column(Boolean, default=False)
    ssw_resposta = Column(Text, nullable=True)
    mensagem = Column(Text, nullable=True)
    tempo_processamento_ms = Column(Integer, default=0)
    dados_extraidos_json = Column(Text, nullable=True)  # JSON completo
    correcoes_json = Column(Text, nullable=True)
    criado_em = Column(DateTime, default=datetime.now)
    atualizado_em = Column(DateTime, default=datetime.now, onupdate=datetime.now)


async def inicializar_banco():
    """Cria as tabelas no banco se não existirem."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Banco de dados inicializado.")


async def salvar_resultado(resultado: RespostaProcessamento):
    """Persiste o resultado do processamento no banco."""
    async with AsyncSessionLocal() as session:
        try:
            registro = RegistroProcessamento(
                job_id=resultado.job_id,
                status=resultado.status.value,
                tipo_documento=resultado.tipo_documento.value,
                numero_cte=resultado.dados_extraidos.numero_cte,
                chave_acesso=resultado.dados_extraidos.chave_acesso,
                score_qualidade=resultado.imagem.score_qualidade,
                angulo_corrigido=resultado.imagem.angulo_corrigido,
                recorte_aplicado=resultado.imagem.recorte_aplicado,
                enviado_ssw=resultado.enviado_ssw,
                ssw_resposta=resultado.ssw_resposta,
                mensagem=resultado.mensagem,
                tempo_processamento_ms=resultado.tempo_processamento_ms,
                dados_extraidos_json=json.dumps(
                    resultado.dados_extraidos.model_dump(), ensure_ascii=False
                ),
                correcoes_json=json.dumps(resultado.imagem.correções_aplicadas),
                criado_em=resultado.criado_em,
            )
            session.add(registro)
            await session.commit()
            await session.refresh(registro)
        except Exception as e:
            logger.error(f"Erro ao salvar resultado no banco: {e}")
            await session.rollback()
            raise


async def buscar_job(job_id: str) -> Optional[StatusJob]:
    """Busca status de um job pelo ID."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(RegistroProcessamento).where(RegistroProcessamento.job_id == job_id)
        )
        reg = result.scalar_one_or_none()

        if not reg:
            return None

        return StatusJob(
            job_id=reg.job_id,
            status=StatusProcessamento(reg.status),
            progresso=100,
            mensagem=reg.mensagem or "",
        )


async def listar_historico(
    pagina: int = 1,
    por_pagina: int = 20,
    status_filtro: Optional[StatusProcessamento] = None,
) -> RespostaHistorico:
    """Lista processamentos com paginação e filtro opcional."""
    async with AsyncSessionLocal() as session:
        query = select(RegistroProcessamento).order_by(
            RegistroProcessamento.criado_em.desc()
        )

        if status_filtro:
            query = query.where(RegistroProcessamento.status == status_filtro.value)

        # Total
        count_result = await session.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar() or 0

        # Paginação
        offset = (pagina - 1) * por_pagina
        query = query.offset(offset).limit(por_pagina)
        result = await session.execute(query)
        registros = result.scalars().all()

        items = [
            ItemHistorico(
                job_id=r.job_id,
                status=StatusProcessamento(r.status),
                tipo_documento=TipoDocumento(r.tipo_documento),
                numero_cte=r.numero_cte,
                score_qualidade=r.score_qualidade,
                enviado_ssw=r.enviado_ssw,
                criado_em=r.criado_em,
            )
            for r in registros
        ]

        return RespostaHistorico(
            total=total,
            pagina=pagina,
            por_pagina=por_pagina,
            items=items,
        )


async def buscar_estatisticas() -> dict:
    """Retorna resumo estatístico do desempenho do agente."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(
                func.count().label("total"),
                func.sum(
                    (RegistroProcessamento.status == StatusProcessamento.APROVADO.value).cast(Integer)
                ).label("aprovados"),
                func.sum(
                    (RegistroProcessamento.status == StatusProcessamento.REJEITADO.value).cast(Integer)
                ).label("rejeitados"),
                func.sum(
                    (RegistroProcessamento.enviado_ssw == True).cast(Integer)
                ).label("enviados_ssw"),
                func.avg(RegistroProcessamento.score_qualidade).label("score_medio"),
                func.avg(RegistroProcessamento.tempo_processamento_ms).label("tempo_medio_ms"),
            )
        )
        row = result.first()

        total = row.total or 0
        aprovados = row.aprovados or 0

        return {
            "total_processamentos": total,
            "aprovados": aprovados,
            "rejeitados": row.rejeitados or 0,
            "enviados_ssw": row.enviados_ssw or 0,
            "taxa_aprovacao_pct": round((aprovados / total * 100) if total > 0 else 0, 1),
            "score_qualidade_medio": round(float(row.score_medio or 0), 1),
            "tempo_medio_processamento_ms": round(float(row.tempo_medio_ms or 0)),
        }
