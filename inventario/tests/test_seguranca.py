"""Testes de segurança do serviço de Inventário: o token é conferido aqui também."""
import jwt
import pytest

from app import config
from tests.conftest import gerar_token

ATIVO = {"patrimonio": "PAT-9", "tipo": "outro", "descricao": "X", "setor": "TI"}


# ---------- autenticação: o serviço confere o token sozinho ----------

def test_rotas_exigem_login(cliente):
    for metodo, rota in [("get", "/ativos"), ("get", "/ativos/1"), ("post", "/ativos")]:
        r = getattr(cliente, metodo)(rota)
        assert r.status_code == 401, rota
        assert r.headers["www-authenticate"] == "Bearer"


def test_token_adulterado(cliente, contas):
    token = contas["ana"]["headers"]["Authorization"] + "x"
    assert cliente.get("/ativos", headers={"Authorization": token}).status_code == 401


def test_token_assinado_com_outro_segredo(cliente):
    falso = jwt.encode(
        {"sub": "1", "perfil": "admin", "iss": config.JWT_EMISSOR, "iat": 1, "exp": 4102444800},
        "segredo-de-outra-pessoa-com-mais-de-32-caracteres", algorithm="HS256",
    )
    assert cliente.get("/ativos", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_token_sem_assinatura_alg_none(cliente):
    falso = jwt.encode(
        {"sub": "1", "perfil": "admin", "iss": config.JWT_EMISSOR, "iat": 1, "exp": 4102444800},
        None, algorithm="none",
    )
    assert cliente.get("/ativos", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


@pytest.mark.parametrize("estrago", [
    {"exp": 1_000_000_000},            # vencido
    {"iss": "outro-sistema"},          # emissor diferente
    {"perfil": "superadmin"},          # perfil que não existe
    {"sub": "abc"},                    # id que não é número
])
def test_token_invalido_e_recusado(cliente, estrago):
    token = gerar_token(2, "solicitante", **estrago)
    assert cliente.get("/ativos", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_sem_perfil_e_recusado(cliente):
    from datetime import datetime, timedelta, timezone
    agora = datetime.now(timezone.utc)
    sem_perfil = jwt.encode({"sub": "2", "iss": config.JWT_EMISSOR, "iat": agora, "exp": agora + timedelta(hours=1)},
                            config.JWT_SEGREDO, algorithm="HS256")
    assert cliente.get("/ativos", headers={"Authorization": f"Bearer {sem_perfil}"}).status_code == 401


# ---------- permissões ----------

def test_solicitante_nao_cadastra_ativo(cliente, contas):
    assert cliente.post("/ativos", headers=contas["ana"]["headers"], json=ATIVO).status_code == 403


# ---------- entrada ----------

def test_campo_extra_e_recusado(cliente, contas):
    r = cliente.post("/ativos", headers=contas["carla"]["headers"], json={**ATIVO, "id": 1})
    assert r.status_code == 422


def test_patrimonio_com_caracteres_estranhos(cliente, contas):
    r = cliente.post("/ativos", headers=contas["carla"]["headers"], json={**ATIVO, "patrimonio": "PAT'; DROP TABLE"})
    assert r.status_code == 422


def test_requisicao_grande_demais(cliente, contas):
    corpo = '{"descricao": "' + "x" * 70000 + '"}'
    r = cliente.post("/ativos", headers={**contas["carla"]["headers"], "Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413
