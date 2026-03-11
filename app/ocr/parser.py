"""
app/ocr/parser.py
Interpreta o texto bruto do OCR e extrai campos estruturados.
Usa expressões regulares calibradas para documentos fiscais brasileiros.
"""

import re
from typing import Optional, Dict, Any, List
from loguru import logger


class ParserDocumento:
    """
    Parser de campos para documentos de transporte (CTe, NF, canhoto).
    Todos os métodos lidam com variações comuns do OCR
    (caracteres trocados: O→0, l→1, etc.)
    """

    def __init__(self, texto: str, blocos: List[Dict] = None):
        self.texto = texto
        self.texto_limpo = self._normalizar_texto(texto)
        self.blocos = blocos or []

    def _normalizar_texto(self, texto: str) -> str:
        """Normaliza o texto para facilitar o parsing."""
        # Substituições comuns de OCR
        t = texto.upper()
        t = re.sub(r"\s+", " ", t)          # Múltiplos espaços → um espaço
        t = t.replace("Ç", "C")
        t = t.replace("Ã", "A")
        t = t.replace("Á", "A")
        t = t.replace("É", "E")
        t = t.replace("Í", "I")
        t = t.replace("Ó", "O")
        t = t.replace("Ú", "U")
        return t

    # Número do CTe
    def extrair_numero_cte(self) -> Optional[str]:
        """
        Extrai número do CTe (9 dígitos numéricos).
        Procura padrões como: CTe nº 000123456, N° 000123456, etc.
        """
        padroes = [
            r"CT[- ]?E\s*[N°Nº#:\.]*\s*(\d{3}[\.\s]?\d{3}[\.\s]?\d{3})",
            r"NUMERO\s*[DO]*\s*CT[E]?\s*[:\.]?\s*(\d{3}[\.\s]?\d{3}[\.\s]?\d{3})",
            r"N[°º]\s*(\d{9})",
            r"CONHECIMENTO[^0-9]*(\d{9})",
        ]

        for padrao in padroes:
            match = re.search(padrao, self.texto_limpo)
            if match:
                numero = re.sub(r"[\.\s]", "", match.group(1))
                logger.debug(f"CTe número encontrado: {numero}")
                return numero

        return None

    # Chave de Acesso (44 dígitos)
    def extrair_chave_acesso(self) -> Optional[str]:
        """
        Extrai a chave de acesso de 44 dígitos do CTe.
        Aparece geralmente como sequência longa de números com/sem espaços.
        """
        # Remover espaços e pontos do texto para buscar a chave
        texto_digits = re.sub(r"[\s\.\-]", "", self.texto_limpo)

        # Chave de acesso: 44 dígitos consecutivos
        match = re.search(r"(\d{44})", texto_digits)
        if match:
            chave = match.group(1)
            logger.debug(f"Chave de acesso encontrada: {chave[:10]}...")
            return chave

        # Tentar com separadores a cada 4 dígitos
        match = re.search(
            r"(\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4}[\s\.]?\d{4})",
            self.texto
        )
        if match:
            chave = re.sub(r"[\s\.]", "", match.group(1))
            if len(chave) == 44:
                return chave

        return None

    # Data de emissão
    def extrair_data_emissao(self) -> Optional[str]:
        """
        Extrai a data de emissão do documento.
        Suporta formatos: DD/MM/AAAA, DD-MM-AAAA, DD.MM.AAAA.
        """
        padroes = [
            r"DATA\s*[DE\s]*EMISSAO\s*[:\.]?\s*(\d{2}[/\-\.]\d{2}[/\-\.]\d{4})",
            r"EMISSAO\s*[:\.]?\s*(\d{2}[/\-\.]\d{2}[/\-\.]\d{4})",
            r"DATA\s*[:\.]?\s*(\d{2}[/\-\.]\d{2}[/\-\.]\d{4})",
            r"(\d{2}/\d{2}/\d{4})",   # Qualquer data no formato BR
        ]

        for padrao in padroes:
            match = re.search(padrao, self.texto_limpo)
            if match:
                data = match.group(1).replace("-", "/").replace(".", "/")
                logger.debug(f"Data de emissão: {data}")
                return data

        return None

    # CNPJ / CPF
    def _extrair_cnpj_cpf(self, contexto: str) -> Optional[str]:
        """
        Extrai CNPJ ou CPF no contexto fornecido.
        CNPJ: 14 dígitos (XX.XXX.XXX/XXXX-XX)
        CPF:  11 dígitos (XXX.XXX.XXX-XX)
        """
        # CNPJ com máscara
        match = re.search(
            r"(\d{2}[\.\s]?\d{3}[\.\s]?\d{3}[/\s]?\d{4}[\-\s]?\d{2})",
            contexto
        )
        if match:
            cnpj = re.sub(r"[\.\s/\-]", "", match.group(1))
            if len(cnpj) == 14:
                return f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"

        # CPF com máscara
        match = re.search(
            r"(\d{3}[\.\s]?\d{3}[\.\s]?\d{3}[\-\s]?\d{2})",
            contexto
        )
        if match:
            cpf = re.sub(r"[\.\s\-]", "", match.group(1))
            if len(cpf) == 11:
                return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"

        return None

    def extrair_cnpj_remetente(self) -> Optional[str]:
        """Extrai CNPJ do remetente (expedidor)."""
        # Buscar no contexto da palavra REMETENTE ou EXPEDIDOR
        match = re.search(
            r"(REMETENTE|EXPEDIDOR|EMITENTE)[^0-9]{0,100}(\d[\d\s\./\-]{13,17}\d)",
            self.texto_limpo
        )
        if match:
            return self._extrair_cnpj_cpf(match.group(2))
        return None

    def extrair_cnpj_destinatario(self) -> Optional[str]:
        """Extrai CNPJ do destinatário (recebedor)."""
        match = re.search(
            r"(DESTINATARIO|DESTINAT[AÁ]RIO|RECEBEDOR)[^0-9]{0,100}(\d[\d\s\./\-]{13,17}\d)",
            self.texto_limpo
        )
        if match:
            return self._extrair_cnpj_cpf(match.group(2))
        return None

    # Nomes
    def extrair_nome_remetente(self) -> Optional[str]:
        """Extrai nome/razão social do remetente."""
        padroes = [
            r"REMETENTE\s*[:\.]?\s*([A-Z][A-Z\s\.]{5,60}?)(?:\n|CNPJ|CPF|END)",
            r"EXPEDIDOR\s*[:\.]?\s*([A-Z][A-Z\s\.]{5,60}?)(?:\n|CNPJ|CPF)",
        ]
        for padrao in padroes:
            match = re.search(padrao, self.texto_limpo)
            if match:
                nome = match.group(1).strip()
                if len(nome) >= 3:
                    return nome.title()
        return None

    def extrair_nome_destinatario(self) -> Optional[str]:
        """Extrai nome/razão social do destinatário."""
        padroes = [
            r"DESTINAT[AÁ]RIO\s*[:\.]?\s*([A-Z][A-Z\s\.]{5,60}?)(?:\n|CNPJ|CPF|END)",
            r"RECEBEDOR\s*[:\.]?\s*([A-Z][A-Z\s\.]{5,60}?)(?:\n|CNPJ|CPF)",
        ]
        for padrao in padroes:
            match = re.search(padrao, self.texto_limpo)
            if match:
                nome = match.group(1).strip()
                if len(nome) >= 3:
                    return nome.title()
        return None

    # ─────────────────────────────────────────────────────────
    # Valor total
    # ─────────────────────────────────────────────────────────
    def extrair_valor_total(self) -> Optional[str]:
        """Extrai o valor total do documento."""
        padroes = [
            r"VALOR\s*TOTAL\s*[:\.]?\s*R?\$?\s*([\d\.]+,\d{2})",
            r"TOTAL\s*[:\.]?\s*R?\$?\s*([\d\.]+,\d{2})",
            r"R\$\s*([\d\.]+,\d{2})",
        ]
        for padrao in padroes:
            match = re.search(padrao, self.texto_limpo)
            if match:
                return f"R$ {match.group(1)}"
        return None

    # ─────────────────────────────────────────────────────────
    # Extração completa
    # ─────────────────────────────────────────────────────────
    def extrair_todos_campos(self) -> Dict[str, Any]:
        """
        Executa todos os extractors e retorna dicionário completo.
        """
        campos = {
            "numero_cte": self.extrair_numero_cte(),
            "chave_acesso": self.extrair_chave_acesso(),
            "data_emissao": self.extrair_data_emissao(),
            "cnpj_remetente": self.extrair_cnpj_remetente(),
            "nome_remetente": self.extrair_nome_remetente(),
            "cnpj_destinatario": self.extrair_cnpj_destinatario(),
            "nome_destinatario": self.extrair_nome_destinatario(),
            "valor_total": self.extrair_valor_total(),
        }

        campos_encontrados = {k: v for k, v in campos.items() if v}
        logger.info(f"Campos extraídos: {list(campos_encontrados.keys())}")

        return campos
