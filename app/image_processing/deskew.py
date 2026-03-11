"""
app/image_processing/deskew.py
Detecta e corrige a inclinação (skew) de documentos fotografados.
Usa transformada de Hough para encontrar o ângulo predominante.
Corrige inclinações de até ±45 graus.
"""

import cv2
import numpy as np
from typing import Tuple
from loguru import logger


def calcular_angulo_inclinacao(img: np.ndarray) -> float:
    """
    Calcula o ângulo de inclinação da imagem usando a Transformada de Hough.

    Converte para escala de cinza → aplica limiarização → detecta linhas →
    calcula ângulo médio ponderado das linhas horizontais detectadas.

    Retorna:
        Ângulo em graus (positivo = sentido horário, negativo = anti-horário).
    """
    # Converter para cinza
    if len(img.shape) == 3:
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        cinza = img.copy()

    # Limiarização adaptativa para realçar bordas de texto
    thresh = cv2.threshold(cinza, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

    # Detector de bordas Canny
    bordas = cv2.Canny(thresh, 50, 150, apertureSize=3)

    # Transformada de Hough para detectar linhas
    linhas = cv2.HoughLines(bordas, 1, np.pi / 180, threshold=100)

    if linhas is None or len(linhas) == 0:
        return 0.0

    angulos = []
    for linha in linhas:
        rho, theta = linha[0]
        # Filtrar apenas linhas próximas do horizontal (±20°) e vertical (±20°)
        angulo_graus = np.degrees(theta)

        # Linhas horizontais: theta ≈ 90°
        if 70 < angulo_graus < 110:
            angulos.append(angulo_graus - 90)
        # Linhas verticais: theta ≈ 0° ou 180°
        elif angulo_graus < 20 or angulo_graus > 160:
            angulos.append(angulo_graus if angulo_graus < 20 else angulo_graus - 180)

    if not angulos:
        return 0.0

    # Mediana para resistir a outliers
    angulo_final = float(np.median(angulos))

    # Limitar a correção máxima a ±45°
    angulo_final = max(-45.0, min(45.0, angulo_final))

    return angulo_final


def calcular_angulo_por_componentes(img: np.ndarray) -> float:
    """
    Método alternativo usando componentes conectados (textos).
    Mais eficaz para documentos com muito texto e poucas linhas retas.
    """
    if len(img.shape) == 3:
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        cinza = img.copy()

    # Binarizar
    _, thresh = cv2.threshold(cinza, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Dilatação horizontal para juntar palavras em linhas
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 1))
    dilatado = cv2.dilate(thresh, kernel, iterations=2)

    # Encontrar contornos das linhas de texto
    contornos, _ = cv2.findContours(dilatado, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    angulos = []
    for cnt in contornos:
        # Ignorar contornos muito pequenos (ruído)
        if cv2.contourArea(cnt) < 500:
            continue
        retangulo = cv2.minAreaRect(cnt)
        angulo = retangulo[-1]

        # Normalizar ângulo para [-45, 45]
        if angulo < -45:
            angulo += 90
        if angulo > 45:
            angulo -= 90

        angulos.append(angulo)

    if not angulos:
        return 0.0

    return float(np.median(angulos))


def rotacionar_imagem(img: np.ndarray, angulo: float) -> np.ndarray:
    """
    Rotaciona a imagem pelo ângulo especificado.
    Ajusta o tamanho do canvas para não cortar bordas.
    """
    h, w = img.shape[:2]
    cx, cy = w // 2, h // 2

    # Matriz de rotação
    M = cv2.getRotationMatrix2D((cx, cy), angulo, 1.0)

    # Calcular novo tamanho para não cortar a imagem
    cos = abs(M[0, 0])
    sin = abs(M[0, 1])
    novo_w = int(h * sin + w * cos)
    novo_h = int(h * cos + w * sin)

    # Ajustar translação para centralizar
    M[0, 2] += (novo_w - w) / 2
    M[1, 2] += (novo_h - h) / 2

    # Aplicar rotação com fundo branco
    img_rotacionada = cv2.warpAffine(
        img, M, (novo_w, novo_h),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255)
    )

    return img_rotacionada


def corrigir_inclinacao(img: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Função principal de deskew.
    Tenta dois métodos e usa o resultado mais confiável.

    Retorna:
        (imagem corrigida, ângulo corrigido em graus)
    """
    # Método 1: Hough Lines
    angulo_hough = calcular_angulo_inclinacao(img)

    # Método 2: Componentes conectados (texto)
    angulo_componentes = calcular_angulo_por_componentes(img)

    # Escolher o ângulo com menor valor absoluto (mais conservador)
    # Se ambos apontam na mesma direção, usar a média
    if angulo_hough * angulo_componentes > 0:  # Mesmo sinal
        angulo = (angulo_hough + angulo_componentes) / 2
    else:
        # Sinais opostos — usar o de menor magnitude
        angulo = angulo_hough if abs(angulo_hough) < abs(angulo_componentes) else angulo_componentes

    # Não corrigir inclinações menores que 0.3° (imperceptíveis)
    if abs(angulo) < 0.3:
        return img, 0.0

    logger.debug(f"Deskew: hough={angulo_hough:.1f}° | componentes={angulo_componentes:.1f}° | aplicado={angulo:.1f}°")

    img_corrigida = rotacionar_imagem(img, -angulo)  # Negativo porque compensamos a inclinação
    return img_corrigida, angulo
