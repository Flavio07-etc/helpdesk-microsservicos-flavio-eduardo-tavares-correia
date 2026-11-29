import json
from pathlib import Path

import httpx
import pytest

WEB = Path(__file__).parent.parent / "app" / "web"


# ---------- a tela ----------

def test_tela_e_servida_pelo_gateway(cliente):
    r = cliente.get("/")
    assert r.status_code == 200 and "HelpDesk TI" in r.text
    assert cliente.get("/app.js").status_code == 200
    assert cliente.get("/estilo.css").status_code == 200


def test_tela_escapa_o_html():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert "const esc =" in js and "onclick" not in js


def test_a_tela_usa_o_mesmo_endereco_do_gateway():
    """A tela chama a API com caminho relativo (const API = ""), então não muda de endereço."""
    assert 'const API = ""' in (WEB / "app.js").read_text(encoding="utf-8")


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


# ---------- encaminhamento ----------

@pytest.mark.parametrize("rota,servico", [
    ("/auth/login", "usuarios"),
    ("/auth/eu", "usuarios"),
    ("/usuarios", "usuarios"),
    ("/usuarios/3", "usuarios"),
    ("/ativos", "inventario"),
    ("/ativos/3", "inventario"),
    ("/chamados", "chamados"),
    ("/chamados/painel", "chamados"),
    ("/chamados/7/comentarios", "chamados"),
    ("/notificacoes", "chamados"),
])
def test_cada_rota_vai_para_o_servico_certo(cliente, rota, servico):
    r = cliente.get(rota)
    assert r.status_code == 200
    assert r.json() == {"servico": servico, "caminho": rota}


def test_rota_desconhecida(cliente, servicos):
    r = cliente.get("/qualquer-coisa")
    assert r.status_code == 404 and servicos.chamadas == []


def test_metodo_corpo_e_consulta_seguem_para_o_servico(cliente, servicos):
    cliente.post("/chamados?origem=tela", json={"titulo": "Teste"})
    pedido = servicos.chamadas[-1]
    assert pedido.method == "POST" and pedido.url.path == "/chamados"
    assert pedido.url.params["origem"] == "tela"
    assert json.loads(pedido.content) == {"titulo": "Teste"}
    assert pedido.headers["content-type"] == "application/json"


def test_filtros_repetidos_na_consulta_nao_se_perdem(cliente, servicos):
    cliente.get("/chamados?status=aberto&status=resolvido")
    assert servicos.chamadas[-1].url.params.get_list("status") == ["aberto", "resolvido"]


def test_repassa_o_token_e_so_o_necessario(cliente, servicos):
    cliente.get("/chamados", headers={
        "Authorization": "Bearer abc", "Cookie": "sessao=1", "X-Qualquer": "1", "X-Forwarded-For": "6.6.6.6",
    })
    pedido = servicos.chamadas[-1]
    assert pedido.headers["authorization"] == "Bearer abc"
    assert "cookie" not in pedido.headers and "x-qualquer" not in pedido.headers


def test_ip_do_cliente_vem_do_gateway_e_nao_do_que_o_cliente_mandou(cliente, servicos):
    cliente.post("/auth/login", json={}, headers={"X-Forwarded-For": "6.6.6.6"})
    assert servicos.chamadas[-1].headers["x-forwarded-for"] != "6.6.6.6"


def test_devolve_status_e_corpo_do_servico(cliente, servicos):
    servicos.resposta = httpx.Response(
        401, json={"detail": "Faça login para continuar."}, headers={"WWW-Authenticate": "Bearer"},
    )
    r = cliente.get("/chamados")
    assert r.status_code == 401
    assert r.json() == {"detail": "Faça login para continuar."}
    assert r.headers["www-authenticate"] == "Bearer"


def test_nao_devolve_cabecalhos_internos_do_servico(cliente):
    assert "x-interno" not in cliente.get("/chamados").headers


# ---------- falhas ----------

def test_servico_fora_do_ar_da_503(cliente, servicos):
    servicos.falha["inventario"] = "fora"
    r = cliente.get("/ativos")
    assert r.status_code == 503 and "indisponível" in r.json()["detail"]
    # os outros serviços continuam respondendo
    assert cliente.get("/chamados").status_code == 200
    assert cliente.get("/usuarios").status_code == 200


def test_servico_lento_da_504(cliente, servicos):
    servicos.falha["chamados"] = "lento"
    assert cliente.get("/chamados").status_code == 504


# ---------- limites ----------

def test_requisicao_grande_demais(cliente):
    r = cliente.post("/chamados", content="x" * 70000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413


# ---------- saúde ----------

def test_saude_com_tudo_no_ar(cliente):
    r = cliente.get("/saude")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "servicos": {"usuarios": "ok", "inventario": "ok", "chamados": "ok"}}


def test_saude_mostra_qual_servico_caiu(cliente, servicos):
    servicos.falha["inventario"] = "fora"
    corpo = cliente.get("/saude").json()
    assert corpo["status"] == "degradado"
    assert corpo["servicos"] == {"usuarios": "ok", "inventario": "fora do ar", "chamados": "ok"}
