"""
app/ssw_integration/xml_builder.py
Monta o arquivo XML no formato exigido pelo SSW para importação.
Usado por transportadoras que utilizam integração via XML em vez de API REST.
"""

import base64
from datetime import datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom
from typing import Optional

from app.schemas import DadosCTe, TipoDocumento


def _texto(elemento: Element, tag: str, valor: Optional[str], obrigatorio: bool = False):
    """Adiciona sub-elemento com texto ao XML, apenas se valor existir."""
    if valor:
        sub = SubElement(elemento, tag)
        sub.text = str(valor)
    elif obrigatorio:
        sub = SubElement(elemento, tag)
        sub.text = ""


def montar_xml_imagem(
    imagem_bytes: bytes,
    dados: DadosCTe,
    tipo_documento: TipoDocumento,
    numero_sequencia: int = 1,
) -> str:
    """
    Monta XML de importação de imagem para o SSW.

    Estrutura padrão esperada pelo SSW Sistema de Transporte:
    <ImportacaoImagem>
      <Documento>
        <NumeroCTE>...</NumeroCTE>
        <TipoDocumento>...</TipoDocumento>
        <Imagem>base64</Imagem>
        ...
      </Documento>
    </ImportacaoImagem>

    Retorna XML como string formatada.
    """
    raiz = Element("ImportacaoImagem")
    raiz.set("versao", "1.0")
    raiz.set("xmlns", "http://www.ssw.inf.br/schemas/imagem")

    # Cabeçalho
    cabecalho = SubElement(raiz, "Cabecalho")
    _texto(cabecalho, "DataGeracao", datetime.now().strftime("%Y-%m-%dT%H:%M:%S"))
    _texto(cabecalho, "Sequencia", str(numero_sequencia))
    _texto(cabecalho, "Origem", "AgenteIA")

    # Documento
    doc = SubElement(raiz, "Documento")
    _texto(doc, "NumeroCTE", dados.numero_cte, obrigatorio=True)
    _texto(doc, "ChaveAcesso", dados.chave_acesso)
    _texto(doc, "TipoDocumento", tipo_documento.value)
    _texto(doc, "DataEmissao", dados.data_emissao)
    _texto(doc, "CNPJRemetente", dados.cnpj_remetente)
    _texto(doc, "NomeRemetente", dados.nome_remetente)
    _texto(doc, "CNPJDestinatario", dados.cnpj_destinatario)
    _texto(doc, "NomeDestinatario", dados.nome_destinatario)
    _texto(doc, "ValorTotal", dados.valor_total)

    # Imagem em base64
    imagem_elem = SubElement(doc, "Imagem")
    imagem_elem.set("formato", "jpeg")
    imagem_elem.set("processadaIA", "true")
    imagem_elem.text = base64.b64encode(imagem_bytes).decode("utf-8")

    # Formatar XML com indentação para legibilidade
    xml_bruto = tostring(raiz, encoding="unicode", xml_declaration=False)
    xml_formatado = minidom.parseString(xml_bruto).toprettyxml(indent="  ")

    # Remover linha em branco extra do toprettyxml
    linhas = [l for l in xml_formatado.split("\n") if l.strip()]
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + "\n".join(linhas[1:])


def salvar_xml(xml_str: str, caminho: str):
    """Salva o XML em arquivo."""
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(xml_str)
