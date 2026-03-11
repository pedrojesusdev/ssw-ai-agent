"""
app/image_processing/corrector.py
Pipeline central de correção de imagem.
Recebe bytes da imagem bruta e retorna bytes da imagem corrigida
junto com metadados do processamento.
"""

import io
import numpy as np
from typing import Tuple, Dict, Any
from loguru import logger

from app.image_processing.deskew import corrigir_inclinacao
from app.image_processing.enhancer import melhorar_imagem
from app.image_processing.cropper import detectar_e_recortar
from app.image_processing.validator import calcular_score_qualidade, calcular_nitidez

try:
    import cv2
    CV2_DISPONIVEL = True
except ImportError:
    CV2_DISPONIVEL = False
    logger.warning("OpenCV não instalado. Usando Pillow como fallback.")

from PIL import Image, ImageFilter, ImageEnhance


def bytes_para_array(dados: bytes) -> np.ndarray:
    """Converte bytes de imagem para array NumPy (BGR para OpenCV)."""
    array = np.frombuffer(dados, dtype=np.uint8)
    img = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Não foi possível decodificar a imagem. Formato inválido.")
    return img


def array_para_bytes(img: np.ndarray, qualidade: int = 92) -> bytes:
    """Converte array NumPy de volta para bytes JPEG."""
    sucesso, buffer = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, qualidade])
    if not sucesso:
        raise ValueError("Falha ao codificar imagem para JPEG.")
    return buffer.tobytes()


def redimensionar_se_necessario(img: np.ndarray, largura_min: int = 800, altura_min: int = 600) -> Tuple[np.ndarray, bool]:
    """
    Redimensiona a imagem se for menor que o mínimo exigido.
    Mantém proporção original.
    """
    h, w = img.shape[:2]

    if w >= largura_min and h >= altura_min:
        return img, False

    fator = max(largura_min / w, altura_min / h)
    novo_w = int(w * fator)
    novo_h = int(h * fator)

    img_redim = cv2.resize(img, (novo_w, novo_h), interpolation=cv2.INTER_LANCZOS4)
    logger.debug(f"Imagem redimensionada: {w}x{h} → {novo_w}x{novo_h}")
    return img_redim, True


def processar_imagem_completo(dados_imagem: bytes, job_id: str = "") -> Tuple[bytes, Dict[str, Any]]:
    """
    Pipeline completo de processamento de imagem.

    Ordem de operações:
      1. Decodificar imagem
      2. Redimensionar se necessário
      3. Calcular nitidez original
      4. Corrigir inclinação (deskew)
      5. Detectar e recortar documento
      6. Melhorar contraste, brilho e nitidez
      7. Calcular score de qualidade final
      8. Retornar bytes e metadados

    Retorna:
        (bytes da imagem corrigida, dicionário com metadados)
    """
    prefixo = f"[{job_id}] " if job_id else ""
    metadados = {
        "score": 0,
        "largura": 0,
        "altura": 0,
        "angulo_corrigido": 0.0,
        "recorte_aplicado": False,
        "nitidez_original": 0.0,
        "nitidez_final": 0.0,
        "correcoes": [],
    }

    # 1. Decodificar
    img = bytes_para_array(dados_imagem)
    h_orig, w_orig = img.shape[:2]
    metadados["largura"] = w_orig
    metadados["altura"] = h_orig
    logger.debug(f"{prefixo}Imagem decodificada: {w_orig}x{h_orig}px")

    # 2. Redimensionar
    img, redimensionada = redimensionar_se_necessario(img)
    if redimensionada:
        metadados["correcoes"].append("redimensionamento")
        metadados["largura"] = img.shape[1]
        metadados["altura"] = img.shape[0]

    # 3. Nitidez original
    nitidez_orig = calcular_nitidez(img)
    metadados["nitidez_original"] = round(nitidez_orig, 2)
    logger.debug(f"{prefixo}Nitidez original: {nitidez_orig:.1f}")

    # 4. Deskew - Corrigir inclinação
    img, angulo = corrigir_inclinacao(img)
    if abs(angulo) > 0.5:
        metadados["angulo_corrigido"] = round(angulo, 2)
        metadados["correcoes"].append(f"deskew ({angulo:+.1f}°)")
        logger.debug(f"{prefixo}Inclinação corrigida: {angulo:+.1f}°")

    # 5. Detectar e recortar documento
    img_recortada, recortou = detectar_e_recortar(img)
    if recortou:
        img = img_recortada
        metadados["recorte_aplicado"] = True
        metadados["correcoes"].append("recorte automático")
        logger.debug(f"{prefixo}Recorte automático aplicado")

    # 6. Melhorar contraste, brilho e nitidez
    img = melhorar_imagem(img)
    metadados["correcoes"].append("melhoria de contraste/nitidez")

    # 7. Score de qualidade final
    nitidez_final = calcular_nitidez(img)
    metadados["nitidez_final"] = round(nitidez_final, 2)
    metadados["score"] = calcular_score_qualidade(img)

    logger.info(
        f"{prefixo}Processamento concluído: score={metadados['score']} | "
        f"nitidez {metadados['nitidez_original']:.1f}→{metadados['nitidez_final']:.1f} | "
        f"correções={metadados['correcoes']}"
    )

    # 8. Converter para bytes
    from config import settings
    imagem_bytes = array_para_bytes(img, qualidade=settings.IMAGEM_QUALIDADE_JPEG)
    return imagem_bytes, metadados
