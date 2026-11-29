import os

# O serviço exige JWT_SEGREDO para subir; nos testes usamos um valor fixo.
os.environ.setdefault("JWT_SEGREDO", "segredo-so-para-testes-com-mais-de-32-caracteres")

import re  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402

import httpx  # noqa: E402
import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import clientes, config  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

# Quem existe no serviço de Usuários (id: (nome, perfil)). Aqui só precisamos do token.
USUARIOS = {1: ("Admin", "admin"), 2: ("Ana", "solicitante"), 3: ("Bia", "solicitante"), 4: ("Carla", "tecnico")}
APELIDOS = {"admin": 1, "ana": 2, "bia": 3, "carla": 4}


def gerar_token(usuario_id: int, perfil: str, /, **mudancas) -> str:
    """Faz um token como o serviço de Usuários faria (use `mudancas` para estragá-lo de propósito)."""
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(usuario_id), "perfil": perfil, "iss": config.JWT_EMISSOR,
             "iat": agora, "exp": agora + timedelta(hours=1)}
    dados.update(mudancas)
    return jwt.encode(dados, config.JWT_SEGREDO, algorithm="HS256")


class ServicosFalsos:
    """Faz o papel dos serviços de Usuários e de Inventário nos testes (sem rede de verdade).

    `falha["inventario"] = "fora"`  -> conexão recusada
    `falha["inventario"] = "lento"` -> estourou o tempo limite
    `falha["inventario"] = "erro"`  -> o serviço respondeu 500
    """

    def __init__(self):
        self.ativos = {1: "Desktop"}
        self.falha: dict[str, str] = {}
        self.chamadas: list[httpx.Request] = []

    def responder(self, request: httpx.Request) -> httpx.Response:
        self.chamadas.append(request)
        servico = request.url.host
        modo = self.falha.get(servico)
        if modo == "fora":
            raise httpx.ConnectError("conexão recusada", request=request)
        if modo == "lento":
            raise httpx.ReadTimeout("demorou demais", request=request)
        if modo == "erro":
            return httpx.Response(500, json={"detail": "erro interno"})

        if servico == "usuarios" and (m := re.fullmatch(r"/usuarios/(\d+)", request.url.path)):
            uid = int(m.group(1))
            if uid in USUARIOS:
                nome, perfil = USUARIOS[uid]
                return httpx.Response(200, json={"id": uid, "nome": nome, "perfil": perfil})
        if servico == "inventario" and (m := re.fullmatch(r"/ativos/(\d+)", request.url.path)):
            aid = int(m.group(1))
            if aid in self.ativos:
                return httpx.Response(200, json={"id": aid, "descricao": self.ativos[aid]})
        return httpx.Response(404, json={"detail": "não encontrado"})


@pytest.fixture
def servicos(monkeypatch):
    falsos = ServicosFalsos()
    monkeypatch.setattr(
        clientes, "criar_cliente",
        lambda: httpx.Client(transport=httpx.MockTransport(falsos.responder), timeout=1.0),
    )
    return falsos


@pytest.fixture
def sessao(monkeypatch):
    """Banco novo, em memória, para cada teste."""
    monkeypatch.setenv("DADOS_EXEMPLO", "0")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def db_de_teste():
        db = Sessao()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = db_de_teste
    yield Sessao
    app.dependency_overrides.clear()


@pytest.fixture
def cliente(sessao, servicos):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def contas():
    return {
        apelido: {"id": uid, "headers": {"Authorization": f"Bearer {gerar_token(uid, USUARIOS[uid][1])}"}}
        for apelido, uid in APELIDOS.items()
    }
