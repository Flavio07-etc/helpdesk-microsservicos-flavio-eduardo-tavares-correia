"""Cria os usuários de exemplo quando o banco está vazio.

Uso apenas em aula: todos têm a mesma senha (variável SENHA_EXEMPLO).
Em produção, rode com DADOS_EXEMPLO=0.

ATENÇÃO: o serviço de Chamados usa os ids 2 (Ana), 3 (Bruno) e 4 (Carla) nos seus dados de
exemplo. Não mude a ordem desta lista.
"""
import os

from sqlalchemy.orm import Session

from app.usuarios import servico as usuarios
from app.usuarios.esquemas import UsuarioCriar

SENHA = os.getenv("SENHA_EXEMPLO", "Helpdesk2026")

USUARIOS = [
    ("Admin TI", "admin@empresa.com", "admin"),          # id 1
    ("Ana Souza", "ana@empresa.com", "solicitante"),     # id 2
    ("Bruno Lima", "bruno@empresa.com", "solicitante"),  # id 3
    ("Carla Dias", "carla@empresa.com", "tecnico"),      # id 4
    ("Diego Rocha", "diego@empresa.com", "tecnico"),     # id 5
]


def carregar(db: Session) -> None:
    if usuarios.listar(db):
        return
    for nome, email, perfil in USUARIOS:
        usuarios.criar(db, UsuarioCriar(nome=nome, email=email, perfil=perfil, senha=SENHA))
