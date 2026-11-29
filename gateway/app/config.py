"""Configurações do gateway, lidas das variáveis de ambiente."""
import os

# Onde estão os serviços (dentro do Docker Compose, o nome do serviço vira o endereço)
USUARIOS_URL = os.getenv("USUARIOS_URL", "http://usuarios:8000").rstrip("/")
INVENTARIO_URL = os.getenv("INVENTARIO_URL", "http://inventario:8000").rstrip("/")
CHAMADOS_URL = os.getenv("CHAMADOS_URL", "http://chamados:8000").rstrip("/")

# Qual serviço atende cada começo de rota (o primeiro pedaço do caminho)
ROTAS = {
    "auth": USUARIOS_URL,
    "usuarios": USUARIOS_URL,
    "ativos": INVENTARIO_URL,
    "chamados": CHAMADOS_URL,
    "notificacoes": CHAMADOS_URL,
}

# Os serviços que aparecem em /saude
SERVICOS = {"usuarios": USUARIOS_URL, "inventario": INVENTARIO_URL, "chamados": CHAMADOS_URL}

# Quanto esperar por um serviço antes de desistir (em segundos)
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "10"))
TIMEOUT_SAUDE_SEGUNDOS = float(os.getenv("TIMEOUT_SAUDE_SEGUNDOS", "2"))

# Tamanho máximo do corpo de uma requisição (em bytes)
TAMANHO_MAXIMO_REQUISICAO = 64 * 1024
