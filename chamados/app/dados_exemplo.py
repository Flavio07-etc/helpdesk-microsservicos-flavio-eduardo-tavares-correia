"""Cria chamados de exemplo quando o banco está vazio (só para aula).

Como este serviço não acessa o banco de Usuários nem o de Inventário, os ids abaixo são os que
esses serviços criam nos seus próprios dados de exemplo (veja os arquivos dados_exemplo.py deles).
"""
from sqlalchemy.orm import Session

from app.chamados import repositorio, servico
from app.chamados.esquemas import ChamadoCriar

# ids criados pelo serviço de Usuários
ANA, BRUNO, CARLA = 2, 3, 4
# ids criados pelo serviço de Inventário
DESKTOP, IMPRESSORA = 1, 2


def carregar(db: Session) -> None:
    if repositorio.listar(db):
        return
    c1 = servico.registrar_abertura(db, ChamadoCriar(
        titulo="Computador não liga", descricao="Apertei o botão e nada acontece.",
        prioridade="alta", ativo_id=DESKTOP), ANA)
    servico.registrar_abertura(db, ChamadoCriar(
        titulo="Impressora atolando papel", descricao="Atola a cada 3 folhas.",
        prioridade="media", ativo_id=IMPRESSORA), BRUNO)
    servico.registrar_abertura(db, ChamadoCriar(
        titulo="Acesso ao sistema de RH", descricao="Preciso de acesso para a nova estagiária.",
        prioridade="baixa"), BRUNO)
    servico.aplicar_atribuicao(db, c1, CARLA)
