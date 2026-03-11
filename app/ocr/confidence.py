"""
app/ocr/confidence.py
Calcula o índice de confiança (0-100%) para cada campo extraído pelo OCR.
Campos com confiança < 80% são marcados para revisão.
"""

import re
from typing import Dict, Any, List, Optional
from loguru import logger


def validar_cnpj(cnpj: str) -> bool:
    """
    Valida CNPJ usando o algoritmo de dígitos verificadores.
    Retorna True se o CNPJ é matematicamente válido.
    """
    apenas_digitos = re.sub(r"\D", "", cnpj)
    if len(apenas_digitos) != 14:
        return False
    if len(set(apenas_digitos)) == 1:
        return False  # Todos dígitos iguais

    def calcular_digito(cnpj_parcial, pesos):
        soma = sum(int(d) * p for d, p in zip(cnpj_parcial, pesos))
        resto = soma % 11
        return 0 if resto < 2 else 11 - resto

    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    d1 = calcular_digito(apenas_digitos[:12], pesos1)
    d2 = calcular_digito(apenas_digitos[:13], pesos2)

    return apenas_digitos[12] == str(d1) and apenas_digitos[13] == str(d2)


def validar_chave_acesso_cte(chave: str) -> bool:
    """
    Valida chave de acesso do CTe (44 dígitos).
    Verifica estrutura básica: UF (2) + AAMM (4) + CNPJ (14) + ...
    """
    apenas_digitos = re.sub(r"\D", "", chave)
    if len(apenas_digitos) != 44:
        return False

    # Verificar UF válida (01-99)
    uf = int(apenas_digitos[:2])
    if uf < 1 or uf > 99:
        return False

    # Verificar modelo (01=NF, 57=CTe, 58=MDF-e, 67=CTe OS)
    modelo = apenas_digitos[20:22]
    if modelo not in ["57", "58", "67", "01", "55", "65"]:
        return False

    return True


def calcular_confianca_numero_cte(numero: Optional[str]) -> float:
    """Score de confiança para número do CTe."""
    if not numero:
        return 0.0

    digitos = re.sub(r"\D", "", numero)
    if len(digitos) == 9:
        return 0.95  # Exatamente 9 dígitos = alta confiança
    elif 7 <= len(digitos) <= 11:
        return 0.70  # Provável, mas pode ter ruído
    return 0.30


def calcular_confianca_chave(chave: Optional[str]) -> float:
    """Score de confiança para chave de acesso."""
    if not chave:
        return 0.0
    if validar_chave_acesso_cte(chave):
        return 0.99
    digitos = re.sub(r"\D", "", chave)
    if len(digitos) == 44:
        return 0.75  # Comprimento correto mas estrutura inválida
    return 0.20


def calcular_confianca_data(data: Optional[str]) -> float:
    """Score de confiança para data."""
    if not data:
        return 0.0

    match = re.match(r"(\d{2})/(\d{2})/(\d{4})", data)
    if not match:
        return 0.30

    dia, mes, ano = int(match.group(1)), int(match.group(2)), int(match.group(3))

    if 1 <= dia <= 31 and 1 <= mes <= 12 and 2000 <= ano <= 2099:
        return 0.95
    return 0.40


def calcular_confianca_cnpj(cnpj: Optional[str]) -> float:
    """Score de confiança para CNPJ."""
    if not cnpj:
        return 0.0
    if validar_cnpj(cnpj):
        return 0.99
    digitos = re.sub(r"\D", "", cnpj)
    if len(digitos) == 14:
        return 0.60
    return 0.20


def calcular_confianca_nome(nome: Optional[str]) -> float:
    """Score de confiança para nome/razão social."""
    if not nome:
        return 0.0
    if len(nome) < 3:
        return 0.10
    if len(nome) >= 10 and re.search(r"[A-Z]{2,}", nome):
        return 0.80
    return 0.60


def calcular_confianca_valor(valor: Optional[str]) -> float:
    """Score de confiança para valor monetário."""
    if not valor:
        return 0.0
    if re.search(r"R\$\s*[\d\.]+,\d{2}", valor):
        return 0.90
    return 0.50


def calcular_confianca_campos(campos: Dict[str, Any], blocos_ocr: List[Dict]) -> Dict[str, float]:
    """
    Calcula e retorna dicionário com score de confiança (0.0 a 1.0)
    para cada campo extraído.

    Campos com score < 0.80 são considerados de baixa confiança
    e devem ser marcados para revisão manual.
    """
    confiancas = {
        "numero_cte": calcular_confianca_numero_cte(campos.get("numero_cte")),
        "chave_acesso": calcular_confianca_chave(campos.get("chave_acesso")),
        "data_emissao": calcular_confianca_data(campos.get("data_emissao")),
        "cnpj_remetente": calcular_confianca_cnpj(campos.get("cnpj_remetente")),
        "nome_remetente": calcular_confianca_nome(campos.get("nome_remetente")),
        "cnpj_destinatario": calcular_confianca_cnpj(campos.get("cnpj_destinatario")),
        "nome_destinatario": calcular_confianca_nome(campos.get("nome_destinatario")),
        "valor_total": calcular_confianca_valor(campos.get("valor_total")),
    }

    # Converter para percentual inteiro
    confiancas_pct = {k: round(v * 100) for k, v in confiancas.items()}

    # Log dos campos com baixa confiança
    baixa_confianca = {k: v for k, v in confiancas_pct.items() if 0 < v < 80}
    if baixa_confianca:
        logger.warning(f"Campos com baixa confiança: {baixa_confianca}")

    return confiancas_pct
