"""
app/agent.py
O CÉREBRO do Agente SSW.
Orquestra todo o pipeline: correção de imagem → OCR → validação → SSW.
"""

import asyncio
from loguru import logger

from config import settings
from app.schemas import (
    RespostaProcessamento,
    ResultadoImagem,
    DadosCTe,
    StatusProcessamento,
    TipoDocumento,
)
from app.image_processing.corrector import processar_imagem_completo
from app.image_processing.classifier import classificar_documento
from app.image_processing.validator import validar_qualidade
from app.ocr.extractor import extrair_dados_ocr
from app.ssw_integration.status_checker import verificar_cte_no_ssw
from app.ssw_integration.sender import enviar_para_ssw
from app.storage.file_manager import salvar_imagem
from app.storage.db_logger import salvar_resultado


class AgentSSW:
    """
    Agente principal de processamento.
    Gerencia o fluxo completo desde a imagem bruta até o SSW.
    """

    async def processar(self, job_id: str, dados_imagem: bytes) -> RespostaProcessamento:
        """
        Executa o pipeline completo de processamento.

        Etapas:
          1. Salva imagem original
          2. Corrige imagem (deskew, contraste, recorte)
          3. Valida qualidade
          4. Classifica tipo de documento
          5. Extrai dados por OCR
          6. Verifica CTe no SSW
          7. Envia para o SSW
          8. Registra resultado no banco
        """
        resultado = RespostaProcessamento(
            job_id=job_id,
            status=StatusProcessamento.PROCESSANDO,
        )

        try:
            # Etapa 1: Salvar imagem original
            logger.debug(f"[{job_id}] Etapa 1/7: Salvando imagem original")
            caminho_original = await asyncio.to_thread(
                salvar_imagem, dados_imagem, job_id, "original"
            )

            # Etapa 2: Processar imagem
            logger.debug(f"[{job_id}] Etapa 2/7: Iniciando correção de imagem")
            imagem_corrigida, metadados_imagem = await asyncio.to_thread(
                processar_imagem_completo, dados_imagem, job_id
            )

            resultado.imagem = ResultadoImagem(
                score_qualidade=metadados_imagem.get("score", 0),
                largura=metadados_imagem.get("largura", 0),
                altura=metadados_imagem.get("altura", 0),
                angulo_corrigido=metadados_imagem.get("angulo_corrigido", 0.0),
                recorte_aplicado=metadados_imagem.get("recorte_aplicado", False),
                nitidez_original=metadados_imagem.get("nitidez_original", 0.0),
                nitidez_final=metadados_imagem.get("nitidez_final", 0.0),
                correções_aplicadas=metadados_imagem.get("correcoes", []),
            )

            # Etapa 3: Validar qualidade
            logger.debug(f"[{job_id}] Etapa 3/7: Validando qualidade (score={resultado.imagem.score_qualidade})")

            if resultado.imagem.score_qualidade < settings.IMAGEM_SCORE_MINIMO:
                logger.warning(
                    f"[{job_id}] Imagem rejeitada por baixa qualidade: "
                    f"score={resultado.imagem.score_qualidade} < mínimo={settings.IMAGEM_SCORE_MINIMO}"
                )
                resultado.status = StatusProcessamento.REJEITADO
                resultado.mensagem = (
                    f"Imagem com qualidade insuficiente (score {resultado.imagem.score_qualidade}/100). "
                    f"Por favor, tire uma nova foto com melhor iluminação e enquadramento."
                )
                await salvar_resultado(resultado)
                return resultado

            # Salvar imagem processada
            await asyncio.to_thread(
                salvar_imagem, imagem_corrigida, job_id, "processada"
            )

            # Etapa 4: Classificar documento
            logger.debug(f"[{job_id}] Etapa 4/7: Classificando tipo de documento")
            tipo = await asyncio.to_thread(classificar_documento, imagem_corrigida)
            resultado.tipo_documento = TipoDocumento(tipo)
            logger.info(f"[{job_id}] Documento classificado como: {resultado.tipo_documento}")

            # Etapa 5: OCR - Extrair dados
            logger.debug(f"[{job_id}] Etapa 5/7: Executando OCR")
            dados_extraidos = await asyncio.to_thread(
                extrair_dados_ocr, imagem_corrigida
            )

            resultado.dados_extraidos = DadosCTe(
                numero_cte=dados_extraidos.get("numero_cte"),
                chave_acesso=dados_extraidos.get("chave_acesso"),
                data_emissao=dados_extraidos.get("data_emissao"),
                cnpj_remetente=dados_extraidos.get("cnpj_remetente"),
                nome_remetente=dados_extraidos.get("nome_remetente"),
                cnpj_destinatario=dados_extraidos.get("cnpj_destinatario"),
                nome_destinatario=dados_extraidos.get("nome_destinatario"),
                valor_total=dados_extraidos.get("valor_total"),
                confianca_campos=dados_extraidos.get("confianca", {}),
            )

            if not resultado.dados_extraidos.numero_cte and not resultado.dados_extraidos.chave_acesso:
                logger.warning(f"[{job_id}] OCR não conseguiu identificar número do CTe")
                resultado.status = StatusProcessamento.APROVADO
                resultado.mensagem = (
                    "Imagem processada, porém não foi possível extrair o número do CTe. "
                    "Verifique os dados manualmente no SSW."
                )
                await salvar_resultado(resultado)
                return resultado

            # Etapa 6: Verificar CTe no SSW
            logger.debug(f"[{job_id}] Etapa 6/7: Verificando CTe {resultado.dados_extraidos.numero_cte} no SSW")
            cte_existe = await verificar_cte_no_ssw(
                resultado.dados_extraidos.numero_cte or resultado.dados_extraidos.chave_acesso
            )

            if not cte_existe:
                logger.warning(f"[{job_id}] CTe não encontrado no SSW: {resultado.dados_extraidos.numero_cte}")
                resultado.status = StatusProcessamento.APROVADO
                resultado.mensagem = (
                    f"Imagem processada com sucesso. "
                    f"Atenção: CTe {resultado.dados_extraidos.numero_cte} não localizado no SSW. "
                    "Verifique se o número está correto."
                )
                await salvar_resultado(resultado)
                return resultado

            # Etapa 7: Enviar para SSW
            logger.debug(f"[{job_id}] Etapa 7/7: Enviando para a API SSW")
            ssw_ok, ssw_mensagem = await enviar_para_ssw(
                imagem_bytes=imagem_corrigida,
                dados=resultado.dados_extraidos,
                tipo_documento=resultado.tipo_documento,
            )

            resultado.enviado_ssw = ssw_ok
            resultado.ssw_resposta = ssw_mensagem
            resultado.status = StatusProcessamento.APROVADO if ssw_ok else StatusProcessamento.ERRO
            resultado.mensagem = (
                "Documento processado e vinculado ao CTe com sucesso no SSW."
                if ssw_ok
                else f"Processamento concluído, mas falha ao enviar para o SSW: {ssw_mensagem}"
            )

        except Exception as e:
            logger.exception(f"[{job_id}] Erro crítico no pipeline: {e}")
            resultado.status = StatusProcessamento.ERRO
            resultado.mensagem = f"Erro interno no processamento: {str(e)}"

        finally:
            await salvar_resultado(resultado)

        return resultado
