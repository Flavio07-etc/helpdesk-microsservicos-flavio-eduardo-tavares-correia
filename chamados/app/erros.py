"""Erros de negócio compartilhados pelos módulos."""


class NaoEncontrado(Exception):
    """O recurso pedido não existe (ou o usuário não pode vê-lo)."""


class RegraDeNegocio(Exception):
    """A operação viola uma regra do sistema."""


class SemPermissao(Exception):
    """O usuário está logado, mas não pode fazer esta operação."""


class ServicoIndisponivel(Exception):
    """Um serviço de que este depende está fora do ar, lento ou respondeu com erro (vira HTTP 503)."""
