import pandas as pd

import app.repositories.base_repository as base_repository


def test_obter_base_tratada_gera_base_quando_arquivo_nao_existe(monkeypatch, tmp_path):
    base_path = tmp_path / "producao_clima.csv"
    monkeypatch.setattr(base_repository, "_cache_base", None)
    monkeypatch.setattr(base_repository, "BASE_TRATADA_PATH", str(base_path))

    chamado = {"executar_pipeline": False}

    def fake_executar_pipeline():
        chamado["executar_pipeline"] = True
        pd.DataFrame(
            [
                {
                    "cod_municipio": 2300101,
                    "nome_municipio": "Aquiraz",
                    "ano": 2019,
                    "produto_cod": 2711,
                    "quantidade_produzida": 10,
                    "area_colhida": 5,
                    "produtividade": 2,
                    "chuva_acumulada": 500,
                    "temperatura_media": 28,
                    "risco": "Baixo",
                }
            ]
        ).to_csv(base_path, index=False, encoding="utf-8")

    monkeypatch.setattr(base_repository, "executar_pipeline", fake_executar_pipeline)

    df = base_repository.obter_base_tratada()

    assert chamado["executar_pipeline"] is True
    assert len(df) == 1
    assert int(df.iloc[0]["cod_municipio"]) == 2300101
    assert int(df.iloc[0]["ano"]) == 2019
