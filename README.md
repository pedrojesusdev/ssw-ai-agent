# 🤖 Agente de IA SSW — Correção Automática de Imagens

Sistema de IA para processar imagens capturadas pelo app mobile do SSW,
corrigindo automaticamente e vinculando ao CTe correspondente.

---

## 📋 Funcionalidades

- ✅ Correção automática de inclinação (deskew)
- ✅ Detecção e recorte do documento
- ✅ Melhoria de contraste, brilho e nitidez
- ✅ OCR em português (EasyOCR + Tesseract)
- ✅ Extração de número CTe, CNPJ, data e valores
- ✅ Integração direta com API SSW
- ✅ Histórico completo com banco de dados
- ✅ API REST documentada (Swagger)

---

## 🖥️ Pré-requisitos

| Requisito | Versão mínima |
|-----------|---------------|
| Python | 3.11+ |
| Tesseract OCR | 5.x |
| Redis | 7.x (opcional) |
| Docker | 24.x (opcional) |

### Instalar Tesseract (Ubuntu/Debian)
```bash
sudo apt-get install tesseract-ocr tesseract-ocr-por tesseract-ocr-eng
```

### Instalar Tesseract (Windows)
Baixar instalador em: https://github.com/UB-Mannheim/tesseract/wiki
Instalar com pacote de idioma "Portuguese".

---

## 🚀 Instalação

```bash
# 1. Clonar projeto
git clone https://[repositorio]/ssw-ai-agent.git
cd ssw-ai-agent

# 2. Criar ambiente virtual
python -m venv venv
source venv/bin/activate    # Linux/Mac
venv\Scripts\activate        # Windows

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Configurar variáveis de ambiente
cp .env.example .env
# Editar .env com seu token SSW e configurações

# 5. Iniciar o agente
python main.py
```

O agente estará disponível em: **http://localhost:8000**
Documentação da API: **http://localhost:8000/docs**

---

## 🐳 Usando Docker (recomendado para produção)

```bash
# Construir e iniciar todos os serviços
docker-compose up -d

# Ver logs
docker-compose logs -f agente-ssw

# Parar
docker-compose down
```

---

## ⚙️ Configuração (.env)

| Variável | Descrição |
|----------|-----------|
| `SECRET_KEY` | Chave de autenticação da API do agente |
| `SSW_BASE_URL` | URL base da API SSW |
| `SSW_API_TOKEN` | Token fornecido pelo suporte SSW |
| `IMAGEM_SCORE_MINIMO` | Score mínimo para aceitar imagem (padrão: 65) |

---

## 📡 Uso da API

### Processar uma imagem
```bash
curl -X POST http://localhost:8000/api/v1/processar-imagem \
  -H "Authorization: Bearer SEU_TOKEN_AQUI" \
  -F "imagem=@/caminho/para/foto.jpg"
```

### Consultar status
```bash
curl http://localhost:8000/api/v1/status/{job_id} \
  -H "Authorization: Bearer SEU_TOKEN_AQUI"
```

### Ver histórico
```bash
curl http://localhost:8000/api/v1/historico?pagina=1&por_pagina=20 \
  -H "Authorization: Bearer SEU_TOKEN_AQUI"
```

---

## 📁 Estrutura do Projeto

```
ssw-ai-agent/
├── main.py                          # Ponto de entrada
├── config.py                        # Configurações centralizadas
├── requirements.txt                 # Dependências Python
├── Dockerfile                       # Containerização
├── docker-compose.yml               # Orquestração de serviços
├── .env.example                     # Modelo de variáveis de ambiente
├── app/
│   ├── routes.py                    # Endpoints REST
│   ├── agent.py                     # Orquestrador principal
│   ├── schemas.py                   # Modelos de dados Pydantic
│   ├── middleware.py                # Auth + rate limiting
│   ├── image_processing/
│   │   ├── corrector.py             # Pipeline de correção
│   │   ├── deskew.py                # Correção de inclinação
│   │   ├── enhancer.py              # Contraste/brilho/nitidez
│   │   ├── cropper.py               # Recorte automático
│   │   ├── validator.py             # Score de qualidade
│   │   └── classifier.py            # Classificação de documento
│   ├── ocr/
│   │   ├── extractor.py             # Extração OCR principal
│   │   ├── parser.py                # Parsing de campos (regex)
│   │   └── confidence.py            # Score de confiança
│   ├── ssw_integration/
│   │   ├── client.py                # Cliente HTTP SSW
│   │   ├── sender.py                # Envio de imagem/dados
│   │   ├── status_checker.py        # Verificação de CTe
│   │   └── xml_builder.py           # Geração de XML
│   └── storage/
│       ├── file_manager.py          # Armazenamento em disco
│       └── db_logger.py             # Log no banco SQLite
└── logs/                            # Arquivos de log
```

---

## 🔒 Segurança

- Todas as rotas exigem `Authorization: Bearer <token>`
- Configurar HTTPS via nginx/proxy reverso em produção
- Credenciais SSW somente em variáveis de ambiente (nunca no código)
- Imagens excluídas automaticamente após 90 dias (LGPD)

---

## 📞 Suporte

Em caso de dúvidas sobre integração com a API SSW, contate:
**Suporte SSW Sistema de Transporte** — www.ssw.inf.br
