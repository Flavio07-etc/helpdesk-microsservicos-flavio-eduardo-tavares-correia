"""O que acontece quando o serviço de Usuários ou o de Inventário não responde."""
import pytest

from tests.test_chamados import abrir


@pytest.mark.parametrize("falha", ["fora", "lento", "erro"])
def test_inventario_com_problema_da_503_e_nao_cria_o_chamado(cliente, contas, servicos, falha):
    servicos.falha["inventario"] = falha
    r = abrir(cliente, contas)
    assert r.status_code == 503
    assert "inventário" in r.json()["detail"]
    assert cliente.get("/chamados", headers=contas["carla"]["headers"]).json() == []


@pytest.mark.parametrize("falha", ["fora", "lento", "erro"])
def test_usuarios_com_problema_da_503_e_o_chamado_continua_aberto(cliente, contas, servicos, falha):
    cid = abrir(cliente, contas).json()["id"]
    servicos.falha["usuarios"] = falha
    r = cliente.patch(f"/chamados/{cid}/atribuir", headers=contas["carla"]["headers"], json={"tecnico_id": contas["carla"]["id"]})
    assert r.status_code == 503
    assert "usuários" in r.json()["detail"]
    assert cliente.get(f"/chamados/{cid}", headers=contas["carla"]["headers"]).json()["status"] == "aberto"


def test_sem_equipamento_abrir_funciona_com_o_inventario_fora_do_ar(cliente, contas, servicos):
    servicos.falha["inventario"] = "fora"
    assert abrir(cliente, contas, ativo_id=None).status_code == 201


def test_listar_painel_e_comentar_funcionam_com_os_outros_servicos_fora_do_ar(cliente, contas, servicos):
    cid = abrir(cliente, contas).json()["id"]
    servicos.falha["usuarios"] = "fora"
    servicos.falha["inventario"] = "fora"
    h = contas["carla"]["headers"]
    assert cliente.get("/chamados", headers=h).status_code == 200
    assert cliente.get("/chamados/painel", headers=h).status_code == 200
    assert cliente.get(f"/chamados/{cid}", headers=h).status_code == 200
    assert cliente.post(f"/chamados/{cid}/comentarios", headers=h, json={"texto": "Anotado."}).status_code == 201
    assert cliente.get("/notificacoes", headers=h).status_code == 200


def test_resposta_503_sugere_tentar_de_novo(cliente, contas, servicos):
    servicos.falha["inventario"] = "fora"
    assert abrir(cliente, contas).headers["retry-after"] == "5"


def test_repassa_o_token_do_usuario_aos_outros_servicos(cliente, contas, servicos):
    cid = abrir(cliente, contas).json()["id"]
    cliente.patch(f"/chamados/{cid}/atribuir", headers=contas["carla"]["headers"], json={"tecnico_id": contas["carla"]["id"]})
    para_inventario, para_usuarios = servicos.chamadas
    assert para_inventario.url.host == "inventario" and para_inventario.url.path == "/ativos/1"
    assert para_inventario.headers["authorization"] == contas["ana"]["headers"]["Authorization"]
    assert para_usuarios.url.host == "usuarios" and para_usuarios.url.path == f"/usuarios/{contas['carla']['id']}"
    assert para_usuarios.headers["authorization"] == contas["carla"]["headers"]["Authorization"]
