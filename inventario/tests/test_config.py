from app.config import ler_segredo


def test_usa_a_variavel_de_ambiente():
    assert ler_segredo({"JWT_SEGREDO": "a" * 40}) == "a" * 40


def test_le_do_arquivo_quando_nao_ha_variavel(tmp_path):
    arquivo = tmp_path / "jwt_segredo"
    arquivo.write_text("b" * 40 + "\n", encoding="utf-8")
    assert ler_segredo({"JWT_SEGREDO_ARQUIVO": str(arquivo)}) == "b" * 40


def test_a_variavel_vence_o_arquivo(tmp_path):
    arquivo = tmp_path / "jwt_segredo"
    arquivo.write_text("b" * 40, encoding="utf-8")
    assert ler_segredo({"JWT_SEGREDO": "a" * 40, "JWT_SEGREDO_ARQUIVO": str(arquivo)}) == "a" * 40


def test_sem_variavel_e_sem_arquivo_o_segredo_fica_vazio(tmp_path):
    assert ler_segredo({}) == ""
    assert ler_segredo({"JWT_SEGREDO_ARQUIVO": str(tmp_path / "nao-existe")}) == ""
