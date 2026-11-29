import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app


class ServicosFalsos:
    """Faz o papel dos três serviços nos testes (sem rede de verdade).

    `falha["chamados"] = "fora"`  -> conexão recusada
    `falha["chamados"] = "lento"` -> estourou o tempo limite
    `resposta`                    -> se definida, é devolvida no lugar da resposta padrão
    """

    def __init__(self):
        self.falha: dict[str, str] = {}
        self.resposta: httpx.Response | None = None
        self.chamadas: list[httpx.Request] = []

    def responder(self, request: httpx.Request) -> httpx.Response:
        self.chamadas.append(request)
        servico = request.url.host
        modo = self.falha.get(servico)
        if modo == "fora":
            raise httpx.ConnectError("conexão recusada", request=request)
        if modo == "lento":
            raise httpx.ReadTimeout("demorou demais", request=request)
        if self.resposta is not None and request.url.path != "/saude":
            return self.resposta
        if request.url.path == "/saude":
            return httpx.Response(200, json={"status": "ok"})
        # cabeçalho "interno" serve para provar que o gateway não devolve tudo o que recebe
        return httpx.Response(200, json={"servico": servico, "caminho": request.url.path},
                              headers={"X-Interno": "nao-deve-vazar"})


@pytest.fixture
def servicos(monkeypatch):
    falsos = ServicosFalsos()
    monkeypatch.setattr(
        main, "criar_cliente",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(falsos.responder), timeout=1.0),
    )
    return falsos


@pytest.fixture
def cliente(servicos):
    with TestClient(app) as c:
        yield c
