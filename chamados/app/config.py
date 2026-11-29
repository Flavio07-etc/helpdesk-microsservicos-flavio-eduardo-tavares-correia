"""Configurações do serviço de Chamados, lidas das variáveis de ambiente."""
import os
from collections.abc import Mapping

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chamados.db")


def ler_segredo(ambiente: Mapping[str, str]) -> str:
    """Segredo dos tokens: da variável JWT_SEGREDO (vinda do .env) ou, se ela não existir, do arquivo
    indicado em JWT_SEGREDO_ARQUIVO (no Docker Compose, um segredo aleatório gerado na primeira vez
    e guardado num volume, sem passar pelo código)."""
    valor = ambiente.get("JWT_SEGREDO", "")
    arquivo = ambiente.get("JWT_SEGREDO_ARQUIVO", "")
    if not valor and arquivo and os.path.isfile(arquivo):
        with open(arquivo, encoding="utf-8") as f:
            valor = f.read().strip()
    return valor


# Os três serviços precisam usar o MESMO segredo. Sem ele o serviço não sobe: com um segredo
# aleatório por serviço, cada um recusaria o token do outro.
JWT_SEGREDO = ler_segredo(os.environ)
if len(JWT_SEGREDO) < 32:
    raise RuntimeError(
        "JWT_SEGREDO não definido ou curto demais (mínimo 32 caracteres). No Docker Compose ele é "
        "gerado sozinho; fora do Docker, defina JWT_SEGREDO (veja .env.example)."
    )

JWT_ALGORITMO = "HS256"
JWT_EMISSOR = "helpdesk-ti"

# Onde estão os outros serviços (dentro do Docker Compose, o nome do serviço vira o endereço)
USUARIOS_URL = os.getenv("USUARIOS_URL", "http://usuarios:8000").rstrip("/")
INVENTARIO_URL = os.getenv("INVENTARIO_URL", "http://inventario:8000").rstrip("/")

# Quanto esperar por uma resposta de outro serviço antes de desistir (em segundos)
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "3"))

# Tamanho máximo do corpo de uma requisição (em bytes)
TAMANHO_MAXIMO_REQUISICAO = 64 * 1024

DOCS_ATIVA = os.getenv("DOCS", "1") == "1"
