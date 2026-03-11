"""
app/schemas.py
Modelos de dados Pydantic para validação automática de
requisições e respostas do Agente SSW.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class TipoDocumento(str, Enum):
    CTE = "cte"
    CANHOTO = "canhoto"
    NOTA_FISCAL = "nota_fiscal"
    COMPROVANTE = "comprovante_entrega"
    DESCONHECIDO = "desconhecido"


class StatusProcessamento(str, Enum):
    AGUARDANDO = "aguardando"
    PROCESSANDO = "processando"
    APROVADO = "aprovado"
    REJEITADO = "rejeitado"
    ERRO = "erro"


# Dados extraídos do documento
class DadosCTe(BaseModel):
    numero_cte: Optional[str] = Field(None, description="Número do CTe extraído pelo OCR")
    chave_acesso: Optional[str] = Field(None, description="Chave de acesso de 44 dígitos")
    data_emissao: Optional[str] = Field(None, description="Data de emissão do documento")
    cnpj_remetente: Optional[str] = Field(None, description="CNPJ do remetente")
    nome_remetente: Optional[str] = Field(None, description="Nome/Razão social do remetente")
    cnpj_destinatario: Optional[str] = Field(None, description="CNPJ do destinatário")
    nome_destinatario: Optional[str] = Field(None, description="Nome/Razão social do destinatário")
    valor_total: Optional[str] = Field(None, description="Valor total do documento")
    confianca_campos: Optional[dict] = Field(
        default_factory=dict, description="Score de confiança por campo (0-100)"
    )


# Resultado do processamento de imagem
class ResultadoImagem(BaseModel):
    score_qualidade: int = Field(0, ge=0, le=100, description="Score de qualidade (0-100)")
    largura: int = Field(0, description="Largura em pixels")
    altura: int = Field(0, description="Altura em pixels")
    angulo_corrigido: float = Field(0.0, description="Ângulo de inclinação corrigido em graus")
    recorte_aplicado: bool = False
    nitidez_original: float = 0.0
    nitidez_final: float = 0.0
    correcoes_aplicadas: List[str] = Field(default_factory=list)


# Resposta completa do processamento
class RespostaProcessamento(BaseModel):
    job_id: str = Field(..., description="ID único do processamento")
    status: StatusProcessamento
    tipo_documento: TipoDocumento = TipoDocumento.DESCONHECIDO
    imagem: ResultadoImagem = Field(default_factory=ResultadoImagem)
    dados_extraidos: DadosCTe = Field(default_factory=DadosCTe)
    enviado_ssw: bool = False
    ssw_resposta: Optional[str] = None
    mensagem: str = ""
    tempo_processamento_ms: int = 0
    criado_em: datetime = Field(default_factory=datetime.now)


# Status de um job assíncrono
class StatusJob(BaseModel):
    job_id: str
    status: StatusProcessamento
    progresso: int = Field(0, ge=0, le=100, description="Progresso em %")
    mensagem: str = ""
    resultado: Optional[RespostaProcessamento] = None


# Histórico de processamentos
class ItemHistorico(BaseModel):
    job_id: str
    status: StatusProcessamento
    tipo_documento: TipoDocumento
    numero_cte: Optional[str] = None
    score_qualidade: int
    enviado_ssw: bool
    criado_em: datetime


class RespostaHistorico(BaseModel):
    total: int
    pagina: int
    por_pagina: int
    items: List[ItemHistorico]
