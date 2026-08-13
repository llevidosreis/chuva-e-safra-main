import numpy as np
import pandas as pd


def limpar_producao(df):
    df = df.copy()
    df['cod_municipio'] = df['cod_municipio'].astype(int)
    df['ano'] = df['ano'].astype(int)
    for col in ['quantidade_produzida', 'area_plantada', 'area_colhida']:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)
    df['nome_municipio'] = df['nome_municipio'].fillna('Desconhecido')
    return df


def limpar_coordenadas(df):
    df = df.copy()
    df['cod_municipio'] = df['cod_municipio'].astype(int)
    df['nome'] = df['nome'].astype(str).str.strip()
    df['latitude'] = pd.to_numeric(df['latitude'], errors='coerce')
    df['longitude'] = pd.to_numeric(df['longitude'], errors='coerce')
    return df


def limpar_chuva(df):
    df = df.copy()
    df['cod_municipio'] = df['cod_municipio'].astype(int)
    df['ano'] = df['ano'].astype(int)
    df['chuva_acumulada'] = pd.to_numeric(df['chuva_acumulada'], errors='coerce')
    df['temperatura_media'] = pd.to_numeric(df['temperatura_media'], errors='coerce')
    return df


def calcular_produtividade(df):
    df = df.copy()
    df['produtividade'] = (df['quantidade_produzida'] / df['area_colhida'].replace(0, np.nan))

    sem_area = df["produtividade"].isna().sum()
    print(f"Área colhida ausente ou zero em {sem_area} de {len(df)} linha(s) — produtividade marcada como ausente.")

    return df


def calcular_risco(df):
    df = df.copy()

    mediana_prod = df["produtividade"].median()
    mediana_chuva = df["chuva_acumulada"].median()

    def risco(linha):
        if pd.isna(linha["produtividade"]) or pd.isna(linha["chuva_acumulada"]):
            return "Sem dado"

        prod_baixa = linha["produtividade"] < mediana_prod
        chuva_baixa = linha["chuva_acumulada"] < mediana_chuva

        if prod_baixa and chuva_baixa:
            return "Alto"
        if prod_baixa or chuva_baixa:
            return "Médio"
        return "Baixo"

    df["risco"] = df.apply(risco, axis=1)

    sem_dado = (df["risco"] == "Sem dado").sum()
    if sem_dado:
        print(f"{sem_dado} registro(s) sem dados suficientes para calcular o risco.")

    return df
