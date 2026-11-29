"""Chamadas HTTP do serviço de Chamados aos serviços de Usuários e de Inventário.

No monólito, estas eram chamadas de função (`usuarios.servico.obter_tecnico`,
`inventario.servico.obter`). Agora há uma rede no meio, então tudo pode falhar:
por isso há tempo limite (timeout) e, se o outro serviço não responder bem, o erro é
ServicoIndisponivel (HTTP 503), em vez de deixar a requisição travada ou dar erro 500.

O token de quem fez a requisição é repassado no cabeçalho Authorization: o outro serviço
confere o token por conta própria.
"""
import logging

import httpx

from app.config import INVENTARIO_URL, TIMEOUT_SEGUNDOS, USUARIOS_URL
from app.erros import NaoEncontrado, RegraDeNegocio, ServicoIndisponivel

log = logging.getLogger("helpdesk.clientes")


def criar_cliente() -> httpx.Client:
    """Cliente HTTP com tempo limite. Os testes trocam esta função por um serviço de mentira."""
    return httpx.Client(timeout=TIMEOUT_SEGUNDOS)


def _buscar(servico: str, url: str, token: str) -> httpx.Response:
    try:
        with criar_cliente() as cliente:
            return cliente.get(url, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as erro:  # fora do ar, conexão recusada, timeout...
        log.warning("Falha ao chamar %s: %s", url, erro.__class__.__name__)
        raise ServicoIndisponivel(
            f"O serviço de {servico} está indisponível no momento. Tente de novo em instantes."
        ) from erro


def _json(servico: str, resposta: httpx.Response) -> dict:
    if resposta.status_code != 200:
        log.warning("Serviço de %s respondeu %s", servico, resposta.status_code)
        raise ServicoIndisponivel(f"O serviço de {servico} respondeu com erro. Tente de novo em instantes.")
    try:
        return resposta.json()
    except ValueError as erro:
        raise ServicoIndisponivel(f"O serviço de {servico} respondeu algo inesperado.") from erro


def obter_ativo(ativo_id: int, token: str) -> dict:
    """Confere se o equipamento existe (GET /ativos/{id} no serviço de Inventário)."""
    resposta = _buscar("inventário", f"{INVENTARIO_URL}/ativos/{ativo_id}", token)
    if resposta.status_code == 404:
        raise NaoEncontrado(f"Ativo {ativo_id} não encontrado.")
    return _json("inventário", resposta)


def obter_tecnico(usuario_id: int, token: str) -> dict:
    """Confere se a pessoa existe e é técnica (GET /usuarios/{id} no serviço de Usuários)."""
    resposta = _buscar("usuários", f"{USUARIOS_URL}/usuarios/{usuario_id}", token)
    if resposta.status_code == 404:
        raise NaoEncontrado(f"Usuário {usuario_id} não encontrado.")
    usuario = _json("usuários", resposta)
    if usuario.get("perfil") != "tecnico":
        raise RegraDeNegocio(f"Usuário {usuario_id} não é técnico.")
    return usuario
