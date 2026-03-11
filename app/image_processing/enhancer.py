"""
app/image_processing/enhancer.py
Melhoria de qualidade visual da imagem:
  - Equalização adaptativa de histograma (CLAHE) para contraste
  - Filtro de nitidez (unsharp mask)
  - Redução de ruído com filtro bilateral
  - Correção de brilho automática
Otimizado para fotos de documentos tiradas em condições adversas
(baixa luminosidade, flash, sombras, câmera de celular).
"""

import cv2
import numpy as np
from loguru import logger


def aplicar_clahe(img: np.ndarray, clip_limit: float = 2.5, grid_size: int = 8) -> np.ndarray:
    """
    Equalização Adaptativa de Histograma com Limite de Contraste (CLAHE).
    Melhora o contraste localmente sem superexpor regiões já claras.
    Excelente para documentos com iluminação irregular.

    clip_limit: Controla amplificação de contraste (valor maior = mais agressivo)
    grid_size: Tamanho do grid para equalização local
    """
    # Converter para LAB (separar luminosidade da cor)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)

    # Aplicar CLAHE apenas no canal L (luminosidade)
    clahe = cv2.createCLAHE(
        clipLimit=clip_limit,
        tileGridSize=(grid_size, grid_size)
    )
    l_equalizado = clahe.apply(l)

    # Reconstituir imagem
    lab_equalizado = cv2.merge([l_equalizado, a, b])
    resultado = cv2.cvtColor(lab_equalizado, cv2.COLOR_LAB2BGR)

    return resultado


def aplicar_unsharp_mask(img: np.ndarray, intensidade: float = 1.5, sigma: float = 1.0) -> np.ndarray:
    """
    Aplica Unsharp Mask para aumentar a nitidez.
    Técnica profissional: subtrai versão borrada para realçar bordas.

    intensidade: Quanto de nitidez adicionar (1.0 = normal, 2.0 = agressivo)
    sigma: Raio do blur gaussiano (maior = realça estruturas maiores)
    """
    borrado = cv2.GaussianBlur(img, (0, 0), sigma)
    nitido = cv2.addWeighted(img, 1.0 + intensidade, borrado, -intensidade, 0)
    return nitido


def reduzir_ruido(img: np.ndarray) -> np.ndarray:
    """
    Reduz ruído usando filtro bilateral.
    Vantagem sobre GaussianBlur: preserva bordas nítidas (textos e linhas).

    Parâmetros configurados para balance entre ruído e preservação de detalhes.
    """
    # Filtro bilateral: d=9 vizinhos, sigmaColor=75, sigmaSpace=75
    return cv2.bilateralFilter(img, d=9, sigmaColor=75, sigmaSpace=75)


def corrigir_brilho_automatico(img: np.ndarray) -> np.ndarray:
    """
    Ajusta automaticamente o brilho se a imagem estiver muito escura ou clara.
    Analisa a luminosidade média e aplica correção proporcional.
    """
    # Calcular luminosidade média
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    brilho_medio = np.mean(cinza)

    # Brilho ideal: entre 100 e 170 (escala 0-255)
    BRILHO_IDEAL_MIN = 100
    BRILHO_IDEAL_MAX = 170

    if BRILHO_IDEAL_MIN <= brilho_medio <= BRILHO_IDEAL_MAX:
        return img  # Já está bom

    # Calcular fator de correção
    brilho_alvo = (BRILHO_IDEAL_MIN + BRILHO_IDEAL_MAX) / 2  # 135

    if brilho_medio > 0:
        fator = brilho_alvo / brilho_medio
    else:
        return img

    # Limitar correção para não distorcer demais
    fator = max(0.5, min(2.0, fator))

    logger.debug(f"Correção de brilho: médio={brilho_medio:.1f} | fator={fator:.2f}")

    # Aplicar correção com conversão para float para evitar overflow
    img_float = img.astype(np.float32) * fator
    img_corrigida = np.clip(img_float, 0, 255).astype(np.uint8)

    return img_corrigida


def remover_sombras(img: np.ndarray) -> np.ndarray:
    """
    Remove sombras suaves de documentos fotografados.
    Técnica: divide pela estimativa de iluminação de baixa frequência.
    Muito útil para fotos com sombra do celular ou iluminação lateral.
    """
    # Converter para float
    img_float = img.astype(np.float32)

    # Estimar iluminação com blur muito forte (captura apenas gradiente de luz)
    kernel_size = 91  # Deve ser ímpar e grande
    iluminacao = cv2.GaussianBlur(img_float, (kernel_size, kernel_size), 0)

    # Dividir imagem pela iluminação estimada
    com_sombra_removida = img_float / (iluminacao + 1e-6) * 128.0

    # Normalizar e converter de volta
    resultado = np.clip(com_sombra_removida, 0, 255).astype(np.uint8)
    return resultado


def melhorar_para_ocr(img: np.ndarray) -> np.ndarray:
    """
    Processamento adicional específico para melhorar legibilidade do OCR.
    Aplicado após a melhoria visual principal.
    Converte para escala de cinza binarizada — ideal para textos.
    """
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Binarização adaptativa de Otsu (automática)
    _, binarizada = cv2.threshold(cinza, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Converter de volta para BGR para manter compatibilidade com o pipeline
    return cv2.cvtColor(binarizada, cv2.COLOR_GRAY2BGR)


def melhorar_imagem(img: np.ndarray, modo_ocr: bool = False) -> np.ndarray:
    """
    Pipeline principal de melhoria de imagem.
    Aplica todas as correções em sequência otimizada.

    modo_ocr: Se True, aplica binarização final otimizada para OCR.
    """
    # 1. Corrigir brilho
    img = corrigir_brilho_automatico(img)

    # 2. Remover sombras suaves
    img = remover_sombras(img)

    # 3. Reduzir ruído (antes do CLAHE para não amplificar ruído)
    img = reduzir_ruido(img)

    # 4. Equalizar contraste adaptativamente
    img = aplicar_clahe(img)

    # 5. Aumentar nitidez
    img = aplicar_unsharp_mask(img)

    # 6. Se for para OCR, binarizar
    if modo_ocr:
        img = melhorar_para_ocr(img)

    return img
