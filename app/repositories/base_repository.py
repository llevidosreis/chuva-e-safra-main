import pandas as pd

from app.core.config import BASE_TRATADA_PATH

_cache_base: pd.DataFrame | None = None


def obter_base_tratada() -> pd.DataFrame:
    """Único ponto de leitura da base tratada. Nunca faz chamada de rede.

    Lê o CSV gerado por pipeline/build_base.py e mantém em cache no processo
    para não reler o disco a cada requisição.
    """
    global _cache_base
    if _cache_base is None:
        df = pd.read_csv(BASE_TRATADA_PATH)
        df["cod_municipio"] = df["cod_municipio"].astype(int)
        df["ano"] = df["ano"].astype(int)
        df["produto_cod"] = df["produto_cod"].astype(int)
        _cache_base = df
    return _cache_base
