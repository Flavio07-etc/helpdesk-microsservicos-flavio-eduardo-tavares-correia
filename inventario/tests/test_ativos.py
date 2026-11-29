ATIVO = {"patrimonio": "PAT-1", "tipo": "computador", "descricao": "Desktop", "setor": "TI"}


def test_tecnico_cadastra_ativo_e_filtra_por_setor(cliente, contas):
    h = contas["carla"]["headers"]
    cliente.post("/ativos", headers=h, json={"patrimonio": "PAT-1", "tipo": "impressora", "descricao": "HP", "setor": "RH"})
    cliente.post("/ativos", headers=h, json={"patrimonio": "PAT-2", "tipo": "computador", "descricao": "Dell", "setor": "TI"})
    assert len(cliente.get("/ativos", params={"setor": "RH"}, headers=h).json()) == 1


def test_admin_tambem_cadastra(cliente, contas):
    assert cliente.post("/ativos", headers=contas["admin"]["headers"], json=ATIVO).status_code == 201


def test_patrimonio_repetido_e_recusado(cliente, contas):
    h = contas["carla"]["headers"]
    assert cliente.post("/ativos", headers=h, json=ATIVO).status_code == 201
    assert cliente.post("/ativos", headers=h, json=ATIVO).status_code == 422


def test_obter_ativo_devolve_o_que_o_servico_de_chamados_precisa(cliente, contas):
    """O serviço de Chamados consulta GET /ativos/{id} para conferir se o equipamento existe."""
    criado = cliente.post("/ativos", headers=contas["carla"]["headers"], json=ATIVO).json()
    r = cliente.get(f"/ativos/{criado['id']}", headers=contas["ana"]["headers"])
    assert r.status_code == 200 and r.json()["patrimonio"] == "PAT-1"


def test_ativo_inexistente(cliente, contas):
    assert cliente.get("/ativos/99", headers=contas["ana"]["headers"]).status_code == 404


def test_solicitante_ve_a_lista(cliente, contas):
    cliente.post("/ativos", headers=contas["carla"]["headers"], json=ATIVO)
    assert len(cliente.get("/ativos", headers=contas["ana"]["headers"]).json()) == 1


def test_saude_nao_exige_login(cliente):
    r = cliente.get("/saude")
    assert r.status_code == 200 and r.json()["status"] == "ok"
