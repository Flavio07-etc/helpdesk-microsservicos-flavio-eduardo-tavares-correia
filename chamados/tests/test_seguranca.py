"""Testes de segurança do serviço de Chamados: token, permissões por perfil e validação de entrada."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import config
from tests.conftest import gerar_token


def abrir(cliente, h, **extra):
    return cliente.post("/chamados", headers=h, json={"titulo": "Teste", "descricao": "Teste", "prioridade": "baixa", **extra})


# ---------- autenticação: o serviço confere o token sozinho ----------

def test_rotas_exigem_login(cliente):
    for metodo, rota in [("get", "/chamados"), ("get", "/chamados/painel"), ("get", "/chamados/1"),
                         ("get", "/notificacoes"), ("post", "/chamados"),
                         ("patch", "/chamados/1/atribuir"), ("patch", "/chamados/1/status"),
                         ("post", "/chamados/1/comentarios")]:
        assert getattr(cliente, metodo)(rota).status_code == 401, rota


def test_token_adulterado(cliente, contas):
    token = contas["ana"]["headers"]["Authorization"] + "x"
    assert cliente.get("/chamados", headers={"Authorization": token}).status_code == 401


def test_token_assinado_com_outro_segredo(cliente):
    falso = jwt.encode({"sub": "1", "perfil": "admin", "iss": config.JWT_EMISSOR, "iat": 1, "exp": 4102444800},
                       "segredo-de-outra-pessoa-com-mais-de-32-caracteres", algorithm="HS256")
    assert cliente.get("/chamados", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_token_sem_assinatura_alg_none(cliente):
    falso = jwt.encode({"sub": "1", "perfil": "admin", "iss": config.JWT_EMISSOR, "iat": 1, "exp": 4102444800},
                       None, algorithm="none")
    assert cliente.get("/chamados", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


@pytest.mark.parametrize("estrago", [
    {"exp": 1_000_000_000},            # vencido
    {"iss": "outro-sistema"},          # emissor diferente
    {"perfil": "superadmin"},          # perfil que não existe
    {"sub": "abc"},                    # id que não é número
])
def test_token_invalido_e_recusado(cliente, estrago):
    token = gerar_token(2, "solicitante", **estrago)
    assert cliente.get("/chamados", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_sem_perfil_e_recusado(cliente):
    agora = datetime.now(timezone.utc)
    sem_perfil = jwt.encode({"sub": "2", "iss": config.JWT_EMISSOR, "iat": agora, "exp": agora + timedelta(hours=1)},
                            config.JWT_SEGREDO, algorithm="HS256")
    assert cliente.get("/chamados", headers={"Authorization": f"Bearer {sem_perfil}"}).status_code == 401


# ---------- permissões ----------

def test_solicitante_nao_ve_chamado_de_outra_pessoa(cliente, contas):
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    assert cliente.get(f"/chamados/{cid}", headers=contas["bia"]["headers"]).status_code == 404
    assert cliente.get("/chamados", headers=contas["bia"]["headers"]).json() == []


def test_solicitante_nao_comenta_no_chamado_de_outra_pessoa(cliente, contas):
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    r = cliente.post(f"/chamados/{cid}/comentarios", headers=contas["bia"]["headers"], json={"texto": "oi"})
    assert r.status_code == 404


def test_solicitante_nao_fecha_chamado_de_outra_pessoa(cliente, contas):
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    r = cliente.patch(f"/chamados/{cid}/status", headers=contas["bia"]["headers"], json={"status": "fechado"})
    assert r.status_code == 404


def test_solicitante_nao_atribui_nem_resolve(cliente, contas):
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    h = contas["ana"]["headers"]
    assert cliente.patch(f"/chamados/{cid}/atribuir", headers=h, json={"tecnico_id": contas["carla"]["id"]}).status_code == 403
    assert cliente.patch(f"/chamados/{cid}/status", headers=h, json={"status": "em_atendimento"}).status_code == 403


def test_nao_da_para_abrir_chamado_em_nome_de_outro(cliente, contas):
    r = abrir(cliente, contas["ana"]["headers"], solicitante_id=contas["bia"]["id"])
    assert r.status_code == 422  # campo extra é recusado


def test_nao_da_para_comentar_em_nome_de_outro(cliente, contas):
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    r = cliente.post(f"/chamados/{cid}/comentarios", headers=contas["ana"]["headers"],
                     json={"texto": "oi", "autor_id": contas["carla"]["id"]})
    assert r.status_code == 422


def test_notificacoes_sao_so_do_proprio_usuario(cliente, contas):
    abrir(cliente, contas["ana"]["headers"])
    assert cliente.get("/notificacoes", headers=contas["bia"]["headers"]).json() == []


def test_o_perfil_vem_do_token_e_nao_do_corpo(cliente, contas):
    """Mandar 'perfil' no corpo não dá poder nenhum."""
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    r = cliente.patch(f"/chamados/{cid}/atribuir", headers=contas["ana"]["headers"],
                      json={"tecnico_id": contas["carla"]["id"], "perfil": "admin"})
    assert r.status_code == 422


# ---------- entrada e respostas ----------

def test_titulo_grande_demais(cliente, contas):
    assert abrir(cliente, contas["ana"]["headers"], titulo="x" * 500).status_code == 422


def test_requisicao_grande_demais(cliente, contas):
    corpo = '{"titulo": "' + "x" * 70000 + '"}'
    r = cliente.post("/chamados", headers={**contas["ana"]["headers"], "Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413


def test_texto_com_html_e_guardado_como_texto(cliente, contas):
    r = abrir(cliente, contas["ana"]["headers"], titulo="<script>alert(1)</script>")
    assert r.status_code == 201 and r.json()["titulo"] == "<script>alert(1)</script>"


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


def test_saude_nao_exige_login(cliente):
    r = cliente.get("/saude")
    assert r.status_code == 200 and r.json()["status"] == "ok"
