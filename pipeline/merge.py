import pandas as pd


def realizar_merge(df_producao, df_coordenadas, df_chuva_safra):
    """Cruza produção + coordenadas + clima por cod_municipio (+ ano). Valida cardinalidade
    e garante que a produção não teve linha duplicada nem perdida no processo."""

    duplicados_coord = df_coordenadas['cod_municipio'].duplicated().sum()
    if duplicados_coord:
        raise ValueError(f"municipio_coordenada tem {duplicados_coord} cod_municipio duplicado(s) — não é 1-para-1.")

    try:
        df_merge = df_producao.merge(
            df_coordenadas[['cod_municipio', 'latitude', 'longitude']],
            on='cod_municipio', how='left', validate='many_to_one', indicator='_com_coordenada'
        )
        df_merge = df_merge.merge(
            df_chuva_safra[['cod_municipio', 'ano', 'chuva_acumulada', 'temperatura_media']],
            on=['cod_municipio', 'ano'], how='left', validate='many_to_one', indicator='_com_clima'
        )
    except pd.errors.MergeError as erro:
        raise ValueError(f"Cardinalidade incompatível no merge: {erro}")

    assert len(df_merge) == len(df_producao), "O merge alterou a quantidade de linhas da produção."

    chave_composta = ['cod_municipio', 'ano', 'produto_cod']
    duplicatas = df_merge.duplicated(subset=chave_composta).sum()
    if duplicatas:
        raise ValueError(f"{duplicatas} linha(s) duplicada(s) na chave composta {chave_composta}.")

    sem_coordenada = (df_merge['_com_coordenada'] == 'left_only').sum()
    sem_clima = (df_merge['_com_clima'] == 'left_only').sum()
    print(f"Merge validado: {len(df_merge)} linhas | Sem coordenada: {sem_coordenada} | Sem clima: {sem_clima}")

    return df_merge.drop(columns=['_com_coordenada', '_com_clima'])
