"""Validação dos tokens JWT (quem emite o token é o serviço de Usuários)."""
import jwt

from app.config import JWT_ALGORITMO, JWT_EMISSOR, JWT_SEGREDO

PERFIS = {"solicitante", "tecnico", "admin"}


class TokenInvalido(Exception):
    pass


def ler(token: str) -> tuple[int, str]:
    """Devolve (id do usuário, perfil) do token, ou lança TokenInvalido."""
    try:
        dados = jwt.decode(
            token, JWT_SEGREDO, algorithms=[JWT_ALGORITMO], issuer=JWT_EMISSOR,
            options={"require": ["exp", "iat", "sub", "iss", "perfil"]},
        )
        perfil = dados["perfil"]
        if not isinstance(perfil, str) or perfil not in PERFIS:
            raise ValueError("perfil desconhecido")
        return int(dados["sub"]), perfil
    except (jwt.PyJWTError, ValueError) as erro:
        raise TokenInvalido() from erro
