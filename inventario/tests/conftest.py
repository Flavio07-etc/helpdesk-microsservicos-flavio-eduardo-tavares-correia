import os

# O serviço exige JWT_SEGREDO para subir; nos testes usamos um valor fixo.
os.environ.setdefault(
    "JWT_SEGREDO", "segredo-so-para-testes-com-mais-de-32-caracteres")

from datetime import datetime, timedelta, timezone  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import config  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

# Quem existe no serviço de Usuários (id, perfil). Aqui só precisamos do token, não do banco deles.
CONTAS = {"admin": (1, "admin"), "ana": (
    2, "solicitante"), "carla": (4, "tecnico")}


def gerar_token(usuario_id: int, perfil: str, /, **mudancas) -> str:
    """Faz um token como o serviço de Usuários faria (use `mudancas` para estragá-lo de propósito)."""
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(usuario_id), "perfil": perfil, "iss": config.JWT_EMISSOR,
             "iat": agora, "exp": agora + timedelta(hours=1)}
    dados.update(mudancas)
    return jwt.encode(dados, config.JWT_SEGREDO, algorithm="HS256")


@pytest.fixture
def sessao(monkeypatch):
    """Banco novo, em memória, para cada teste."""
    monkeypatch.setenv("DADOS_EXEMPLO", "0")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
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
def cliente(sessao):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def contas():
    return {
        apelido: {"id": uid, "headers": {
            "Authorization": f"Bearer {gerar_token(uid, perfil)}"}}
        for apelido, (uid, perfil) in CONTAS.items()
    }
