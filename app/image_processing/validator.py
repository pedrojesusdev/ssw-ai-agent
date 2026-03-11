"""
app/image_processing/validator.py
Avalia a qualidade da imagem com score de 0 a 100.
Verifica nitidez, contraste, tamanho e legibilidade estimada.
"""

import cv2
import numpy as np
from loguru import logger


def calcular_nitidez(img: np.ndarray) -> float:
    """
    Calcula nitidez usando Variância do Laplaciano.
    Valores mais altos = imagem mais nítida.
    Referência: < 50 borrada, > 200 nítida.
    """
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    laplaciano = cv2.Laplacian(cinza, cv2.CV_64F)
    return float(laplaciano.var())


def calcular_contraste(img: np.ndarray) -> float:
    """
    Calcula o contraste como desvio padrão da luminosidade.
    Documentos bem fotografados: desvio > 40.
    """
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    return float(cinza.std())


def calcular_brilho_medio(img: np.ndarray) -> float:
    """Calcula brilho médio da imagem (0=preto, 255=branco)."""
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    return float(cinza.mean())


def verificar_tamanho(img: np.ndarray) -> int:
    """
    Verifica se a imagem tem tamanho adequado para OCR.
    Retorna score 0-25 baseado nas dimensões.
    """
    h, w = img.shape[:2]
    pixels_totais = h * w

    if pixels_totais >= 1_920_000:
        return 25
    elif pixels_totais >= 921_600:
        return 20
    elif pixels_totais >= 480_000:
        return 15
    elif pixels_totais >= 192_000:
        return 8
    else:
        return 2


def score_nitidez(valor: float) -> int:
    """Converte valor de nitidez para score 0-35."""
    if valor >= 500:    return 35
    elif valor >= 300:  return 30
    elif valor >= 200:  return 25
    elif valor >= 100:  return 18
    elif valor >= 50:   return 10
    elif valor >= 20:   return 5
    else:               return 0


def score_contraste(valor: float) -> int:
    """Converte valor de contraste para score 0-25."""
    if valor >= 70:     return 25
    elif valor >= 50:   return 20
    elif valor >= 40:   return 15
    elif valor >= 25:   return 8
    elif valor >= 15:   return 4
    else:               return 0


def score_brilho(brilho: float) -> int:
    """
    Avalia se o brilho está em faixa adequada (score 0-15).
    Faixa ideal: 80-200.
    """
    if 80 <= brilho <= 200:   return 15
    elif 60 <= brilho <= 220: return 10
    elif 40 <= brilho <= 240: return 5
    else:                     return 0


def validar_qualidade(img: np.ndarray) -> bool:
    """
    Verifica rapidamente se a imagem tem qualidade mínima para OCR.
    Retorna True se aprovada, False se deve ser rejeitada.
    """
    from config import settings
    return calcular_score_qualidade(img) >= settings.IMAGEM_SCORE_MINIMO


def calcular_score_qualidade(img: np.ndarray) -> int:
    """
    Calcula o score geral de qualidade da imagem (0-100).

    Composição:
      - Nitidez:   35 pontos (mais importante para OCR)
      - Tamanho:   25 pontos
      - Contraste: 25 pontos
      - Brilho:    15 pontos

    Score >= 65: Aprovado para processamento OCR
    Score < 65:  Rejeitado, nova foto solicitada
    """
    nitidez = calcular_nitidez(img)
    contraste = calcular_contraste(img)
    brilho = calcular_brilho_medio(img)

    pts_nitidez = score_nitidez(nitidez)
    pts_tamanho = verificar_tamanho(img)
    pts_contraste = score_contraste(contraste)
    pts_brilho = score_brilho(brilho)

    total = pts_nitidez + pts_tamanho + pts_contraste + pts_brilho

    logger.debug(
        f"Qualidade: nitidez={nitidez:.1f}({pts_nitidez}pts) | "
        f"tamanho={pts_tamanho}pts | contraste={contraste:.1f}({pts_contraste}pts) | "
        f"brilho={brilho:.1f}({pts_brilho}pts) | TOTAL={total}/100"
    )

    return min(100, total)
