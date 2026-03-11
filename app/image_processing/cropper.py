"""
app/image_processing/cropper.py
Detecta automaticamente o documento na foto e aplica recorte
com correção de perspectiva (transforma foto em ângulo para visão frontal).
Funciona com CTe, canhotos, NF e comprovantes.
"""

import cv2
import numpy as np
from typing import Tuple, Optional
from loguru import logger


def ordenar_pontos(pts: np.ndarray) -> np.ndarray:
    """
    Ordena 4 pontos no sentido: [top-left, top-right, bottom-right, bottom-left].
    Necessário para a transformação de perspectiva.
    """
    rect = np.zeros((4, 2), dtype=np.float32)
    soma = pts.sum(axis=1)
    rect[0] = pts[np.argmin(soma)]   # top-left: menor soma x+y
    rect[2] = pts[np.argmax(soma)]   # bottom-right: maior soma x+y
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]   # top-right: menor y-x
    rect[3] = pts[np.argmax(diff)]   # bottom-left: maior y-x
    return rect


def transformar_perspectiva(img: np.ndarray, pontos: np.ndarray) -> np.ndarray:
    """
    Aplica transformação de perspectiva nos 4 pontos detectados.
    Resultado: documento em visão frontal perfeita (bird's eye view).
    """
    rect = ordenar_pontos(pontos)
    (tl, tr, br, bl) = rect

    # Calcular largura do documento resultante
    largura_inferior = np.linalg.norm(br - bl)
    largura_superior = np.linalg.norm(tr - tl)
    largura = int(max(largura_inferior, largura_superior))

    # Calcular altura do documento resultante
    altura_direita = np.linalg.norm(tr - br)
    altura_esquerda = np.linalg.norm(tl - bl)
    altura = int(max(altura_direita, altura_esquerda))

    # Pontos de destino (retângulo perfeito)
    destino = np.array([
        [0, 0],
        [largura - 1, 0],
        [largura - 1, altura - 1],
        [0, altura - 1],
    ], dtype=np.float32)

    # Calcular e aplicar matriz de perspectiva
    M = cv2.getPerspectiveTransform(rect, destino)
    transformada = cv2.warpPerspective(img, M, (largura, altura))

    return transformada


def detectar_contorno_documento(img: np.ndarray) -> Optional[np.ndarray]:
    """
    Detecta o contorno principal do documento na imagem.
    Usa pipeline: cinza → blur → bordas Canny → contornos → quadrilátero maior.

    Retorna:
        Array com 4 pontos do quadrilátero, ou None se não detectado.
    """
    # Pré-processamento
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(cinza, (5, 5), 0)

    # Detecção de bordas
    bordas = cv2.Canny(blur, 50, 200)

    # Dilatar bordas para fechar pequenas lacunas
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    bordas = cv2.dilate(bordas, kernel, iterations=2)

    # Encontrar contornos externos
    contornos, _ = cv2.findContours(bordas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contornos:
        return None

    # Ordenar por área (maior primeiro)
    contornos = sorted(contornos, key=cv2.contourArea, reverse=True)

    h, w = img.shape[:2]
    area_imagem = h * w

    for cnt in contornos[:5]:  # Verificar os 5 maiores contornos
        area = cv2.contourArea(cnt)

        # Documento deve ocupar pelo menos 20% e no máximo 99% da imagem
        if area < area_imagem * 0.20 or area > area_imagem * 0.99:
            continue

        # Aproximar o contorno para um polígono
        perimetro = cv2.arcLength(cnt, True)
        aproximado = cv2.approxPolyDP(cnt, 0.02 * perimetro, True)

        # Queremos especificamente um quadrilátero (4 pontos)
        if len(aproximado) == 4:
            return aproximado.reshape(4, 2).astype(np.float32)

    return None


def recorte_simples(img: np.ndarray, margem: float = 0.02) -> np.ndarray:
    """
    Recorte simples removendo bordas escuras/claras da imagem.
    Usado como fallback quando não é possível detectar o documento.

    margem: Percentual de margem a remover em cada lado.
    """
    h, w = img.shape[:2]
    margem_px_h = int(h * margem)
    margem_px_w = int(w * margem)

    return img[margem_px_h:h-margem_px_h, margem_px_w:w-margem_px_w]


def detectar_e_recortar(img: np.ndarray) -> Tuple[np.ndarray, bool]:
    """
    Função principal de recorte.
    Tenta detectar o documento e aplicar transformação de perspectiva.
    Se não conseguir detectar, retorna a imagem original sem modificação.

    Retorna:
        (imagem recortada, True se recorte foi aplicado)
    """
    h, w = img.shape[:2]

    # Tentar detectar contorno do documento
    pontos = detectar_contorno_documento(img)

    if pontos is not None:
        try:
            img_recortada = transformar_perspectiva(img, pontos)

            # Verificar se o resultado tem tamanho razoável
            h_r, w_r = img_recortada.shape[:2]
            if w_r > 100 and h_r > 100:
                logger.debug(f"Recorte aplicado: {w}x{h} → {w_r}x{h_r}px")
                return img_recortada, True
        except Exception as e:
            logger.debug(f"Falha na transformação de perspectiva: {e}")

    # Fallback: retorna imagem original sem recorte
    return img, False
