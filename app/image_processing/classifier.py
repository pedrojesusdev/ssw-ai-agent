"""
app/image_processing/classifier.py
Classifica o tipo de documento: CTe, canhoto, nota fiscal ou comprovante.
Usa combinação de análise de texto OCR rápido + heurísticas visuais.
"""

import cv2
import numpy as np
from loguru import logger

try:
    import easyocr
    _reader = None

    def _get_reader():
        global _reader
        if _reader is None:
            _reader = easyocr.Reader(["pt", "en"], gpu=False, verbose=False)
        return _reader

    EASYOCR_DISPONIVEL = True
except ImportError:
    EASYOCR_DISPONIVEL = False


# Palavras-chave por tipo de documento
PALAVRAS_CTE = [
    "conhecimento de transporte",
    "ct-e", "cte",
    "chave de acesso",
    "cfop",
    "remetente",
    "destinatário",
    "tomador",
    "modal",
]

PALAVRAS_CANHOTO = [
    "canhoto",
    "recebemos",
    "recebi",
    "entregue",
    "assinatura",
    "data de recebimento",
    "nome legível",
    "rg do recebedor",
]

PALAVRAS_NOTA_FISCAL = [
    "nota fiscal",
    "nf-e",
    "nfe",
    "danfe",
    "nota fiscal eletrônica",
    "valor total da nota",
    "base de cálculo",
    "icms",
    "iss",
]

PALAVRAS_COMPROVANTE = [
    "comprovante",
    "protocolo",
    "entregue com sucesso",
    "confirmação de entrega",
    "rastreamento",
]


def extrair_texto_rapido(img: np.ndarray) -> str:
    """
    Extração rápida de texto para classificação.
    Usa apenas as primeiras linhas da imagem (cabeçalho).
    """
    # Usar apenas o terço superior (cabeçalho do documento)
    h = img.shape[0]
    cabecalho = img[: h // 3, :]

    if EASYOCR_DISPONIVEL:
        try:
            reader = _get_reader()
            resultados = reader.readtext(cabecalho, detail=0, paragraph=True)
            return " ".join(resultados).lower()
        except Exception:
            pass

    # Fallback: análise apenas pelo aspecto visual
    return ""


def classificar_por_texto(texto: str) -> str:
    """
    Classifica o documento baseado nas palavras-chave encontradas.
    Retorna o tipo com maior pontuação.
    """
    if not texto:
        return "desconhecido"

    pontuacao = {
        "cte": sum(1 for kw in PALAVRAS_CTE if kw in texto),
        "canhoto": sum(1 for kw in PALAVRAS_CANHOTO if kw in texto),
        "nota_fiscal": sum(1 for kw in PALAVRAS_NOTA_FISCAL if kw in texto),
        "comprovante_entrega": sum(1 for kw in PALAVRAS_COMPROVANTE if kw in texto),
    }

    melhor = max(pontuacao, key=pontuacao.get)
    if pontuacao[melhor] == 0:
        return "desconhecido"

    return melhor


def classificar_por_aspectos_visuais(img: np.ndarray) -> str:
    """
    Classificação heurística por características visuais.
    Usado quando o texto não foi suficiente.

    Heurísticas:
    - CTe: documento horizontal, muito texto denso
    - Canhoto: pequeno, campos de assinatura
    - NF: muitas linhas horizontais (tabela de produtos)
    """
    h, w = img.shape[:2]
    proporcao = w / h if h > 0 else 1.0

    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Detectar linhas horizontais (tabelas)
    kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
    linhas_h = cv2.morphologyEx(cinza, cv2.MORPH_OPEN, kernel_h)
    qtd_linhas = np.sum(linhas_h > 128) / (w + 1)

    # Documento muito pequeno/estreito = provavelmente canhoto
    if h < 600 or proporcao > 2.5:
        return "canhoto"

    # Muitas linhas horizontais = tabela = NF
    if qtd_linhas > 15:
        return "nota_fiscal"

    # Documento largo e com texto = CTe
    if proporcao > 1.2:
        return "cte"

    return "desconhecido"


def classificar_documento(img: np.ndarray) -> str:
    """
    Função principal de classificação.
    Combina análise de texto e visual.

    Retorna:
        String com tipo: 'cte', 'canhoto', 'nota_fiscal',
        'comprovante_entrega' ou 'desconhecido'
    """
    # Tentativa 1: por texto OCR rápido
    texto = extrair_texto_rapido(img)
    tipo_texto = classificar_por_texto(texto)

    if tipo_texto != "desconhecido":
        logger.debug(f"Documento classificado por texto: {tipo_texto}")
        return tipo_texto

    # Tentativa 2: por características visuais
    tipo_visual = classificar_por_aspectos_visuais(img)
    logger.debug(f"Documento classificado por aspectos visuais: {tipo_visual}")
    return tipo_visual
