"""
app/ocr/extractor.py
Extração de dados por OCR.
Usa EasyOCR como motor principal e Tesseract como fallback.
Retorna dados estruturados com índice de confiança por campo.
"""

import re
import cv2
import numpy as np
from typing import Dict, Any, Optional
from loguru import logger

from app.ocr.parser import ParserDocumento
from app.ocr.confidence import calcular_confianca_campos

# EasyOCR
try:
    import easyocr
    _reader_ocr = None

    def _get_reader():
        global _reader_ocr
        if _reader_ocr is None:
            logger.info("Inicializando EasyOCR (primeira execução pode demorar)...")
            _reader_ocr = easyocr.Reader(["pt", "en"], gpu=False, verbose=False)
            logger.info("EasyOCR pronto.")
        return _reader_ocr

    EASYOCR_OK = True
except ImportError:
    EASYOCR_OK = False
    logger.warning("EasyOCR não disponível. Usando somente Tesseract.")

# Tesseract
try:
    import pytesseract
    from config import settings
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    TESSERACT_OK = True
except ImportError:
    TESSERACT_OK = False
    logger.warning("Tesseract não disponível.")


def _preprocessar_para_ocr(img: np.ndarray) -> np.ndarray:
    """
    Pré-processamento específico para melhorar resultado do OCR.
    Converte para cinza e binariza.
    """
    if len(img.shape) == 3:
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        cinza = img.copy()

    # Binarização adaptativa (melhor para iluminação não uniforme)
    binarizada = cv2.adaptiveThreshold(
        cinza, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11,
        C=2
    )

    # Aumentar ligeiramente para melhorar leitura de fontes pequenas
    escala = 1.5
    h, w = binarizada.shape
    ampliada = cv2.resize(binarizada, (int(w * escala), int(h * escala)), interpolation=cv2.INTER_CUBIC)

    return ampliada


def extrair_com_easyocr(img: np.ndarray) -> Dict[str, Any]:
    """
    Extração usando EasyOCR.
    Retorna texto completo e lista de resultados com coordenadas e confiança.
    """
    reader = _get_reader()
    resultados = reader.readtext(img, detail=1, paragraph=False)

    # resultados: lista de ([bbox], texto, confiança)
    texto_completo = "\n".join([r[1] for r in resultados])
    blocos = [
        {"texto": r[1], "confianca": r[2], "bbox": r[0]}
        for r in resultados
        if r[2] > 0.1  # Filtrar resultados com confiança muito baixa
    ]

    logger.debug(f"EasyOCR: {len(blocos)} blocos de texto extraídos")
    return {"texto": texto_completo, "blocos": blocos}


def extrair_com_tesseract(img: np.ndarray) -> Dict[str, Any]:
    """
    Extração usando Tesseract como fallback.
    """
    from config import settings
    config_tess = f"--oem 3 --psm 6 -l {settings.TESSERACT_LANG}"
    texto = pytesseract.image_to_string(img, config=config_tess)

    # Dados detalhados com confiança
    dados = pytesseract.image_to_data(img, config=config_tess, output_type=pytesseract.Output.DICT)

    blocos = []
    for i, conf in enumerate(dados["conf"]):
        if isinstance(conf, (int, float)) and conf > 10:
            blocos.append({
                "texto": dados["text"][i],
                "confianca": conf / 100.0,
                "bbox": None,
            })

    logger.debug(f"Tesseract: {len(blocos)} blocos de texto extraídos")
    return {"texto": texto, "blocos": blocos}


def extrair_dados_ocr(img: np.ndarray) -> Dict[str, Any]:
    """
    Função principal de extração OCR.
    Tenta EasyOCR primeiro; usa Tesseract como fallback.

    Retorna dicionário com todos os campos extraídos:
    {
        numero_cte, chave_acesso, data_emissao,
        cnpj_remetente, nome_remetente,
        cnpj_destinatario, nome_destinatario,
        valor_total, confianca
    }
    """
    # Pré-processar para OCR
    img_ocr = _preprocessar_para_ocr(img)

    resultado_ocr = None
    metodo_usado = None

    # Tentar EasyOCR
    if EASYOCR_OK:
        try:
            resultado_ocr = extrair_com_easyocr(img_ocr)
            metodo_usado = "easyocr"
        except Exception as e:
            logger.warning(f"EasyOCR falhou: {e}. Tentando Tesseract...")

    # Fallback: Tesseract
    if resultado_ocr is None and TESSERACT_OK:
        try:
            resultado_ocr = extrair_com_tesseract(img_ocr)
            metodo_usado = "tesseract"
        except Exception as e:
            logger.error(f"Tesseract também falhou: {e}")

    if resultado_ocr is None:
        logger.error("Nenhum motor OCR disponível ou ambos falharam.")
        return {}

    texto = resultado_ocr.get("texto", "")
    logger.debug(f"OCR via {metodo_usado}: {len(texto)} caracteres extraídos")

    # ── Parsear campos do documento ───────────────────────────
    parser = ParserDocumento(texto, resultado_ocr.get("blocos", []))
    campos = parser.extrair_todos_campos()

    # ── Calcular confiança por campo ──────────────────────────
    campos["confianca"] = calcular_confianca_campos(campos, resultado_ocr.get("blocos", []))
    campos["metodo_ocr"] = metodo_usado
    campos["texto_bruto"] = texto

    return campos
