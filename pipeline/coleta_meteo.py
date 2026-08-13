import os
import re
import sqlite3
import time
import unicodedata
from datetime import datetime

import pandas as pd

from pipeline.coleta_ibge import requisitar_json

from app.core.config import DATA_DIR


def normalizar_nome(texto):
    if not texto:
        return ""
    texto = texto.lower().strip()
    texto = unicodedata.normalize('NFD', texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != 'Mn')
    texto = re.sub(r'[^a-z0-9\s]', '', texto)
    return re.sub(r'\s+', ' ', texto).strip()


def buscar_coordenadas(nome_municipio, uf_esperada="Ceará", max_retries=3):
    """Geocodifica um município via Open-Meteo, validando o estado (admin1) retornado."""
    params = {"name": nome_municipio, "country": "BR", "count": 10, "language": "pt"}
    dados = requisitar_json("https://geocoding-api.open-meteo.com/v1/search",
                             params=params, timeout=10, max_retries=max_retries)

    resultados = (dados or {}).get("results", [])
    if not resultados:
        print(f"'{nome_municipio}': não encontrado.")
        return None, None

    for lugar in resultados:
        estado = lugar.get("admin1", "")
        if uf_esperada.lower() in estado.lower() or "cear" in estado.lower():
            return lugar["latitude"], lugar["longitude"]

    print(f"'{nome_municipio}': encontrado, mas fora de {uf_esperada} ({[l.get('admin1') for l in resultados]}).")
    return None, None


class GerenciadorCoordenadas:
    """Cache de coordenadas municipais para não geocodificar o mesmo município duas vezes."""

    def __init__(self, db_path="dados_tratados/municipio_coordenada.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS municipio_coordenada (
                cod_municipio INTEGER PRIMARY KEY, nome TEXT NOT NULL, uf TEXT NOT NULL,
                latitude REAL, longitude REAL, data_atualizacao TEXT)""")

    def obter(self, cod_municipio):
        with sqlite3.connect(self.db_path) as conn:
            linha = conn.execute(
                "SELECT latitude, longitude FROM municipio_coordenada WHERE cod_municipio = ?",
                (cod_municipio,)
            ).fetchone()
        return {'latitude': linha[0], 'longitude': linha[1]} if linha else None

    def salvar(self, cod_municipio, nome, uf, latitude, longitude):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO municipio_coordenada
                   (cod_municipio, nome, uf, latitude, longitude, data_atualizacao) VALUES (?, ?, ?, ?, ?, ?)""",
                (cod_municipio, nome, uf, latitude, longitude, datetime.now().isoformat())
            )

    def obter_ou_buscar(self, cod_municipio, nome, uf="Ceará"):
        cache = self.obter(cod_municipio)
        if cache:
            return cache
        lat, lon = buscar_coordenadas(nome, uf_esperada=uf)
        self.salvar(cod_municipio, nome, uf, lat, lon)
        time.sleep(0.3)
        return {'latitude': lat, 'longitude': lon} if lat is not None else None


class GerenciadorClimaDiario:
    """Cache de clima diário por município (dados que praticamente não mudam
    para anos passados). Evita rechamar a Open-Meteo para municípios já
    coletados numa execução anterior — essencial porque essa API tem rate
    limit por IP e o pipeline roda em lotes de 50 municípios de uma vez."""

    def __init__(self, db_path=None):
        self.db_path = db_path or os.path.join(DATA_DIR, "clima_diario.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS clima_diario (
                cod_municipio INTEGER, data TEXT, precipitacao REAL, temperatura_max REAL,
                PRIMARY KEY (cod_municipio, data))""")

    def obter(self, cod_municipio, data_inicio, data_fim):
        """Retorna o DataFrame diário só se o intervalo pedido estiver
        integralmente no cache; caso contrário retorna None (é mais simples
        e seguro refazer o intervalo todo do que tentar mesclar buracos)."""
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql_query(
                "SELECT data, precipitacao, temperatura_max FROM clima_diario "
                "WHERE cod_municipio = ? AND data BETWEEN ? AND ? ORDER BY data",
                conn, params=(cod_municipio, data_inicio, data_fim)
            )
        if df.empty:
            return None
        dias_esperados = len(pd.date_range(data_inicio, data_fim, freq='D'))
        if len(df) < dias_esperados:
            return None  # intervalo incompleto no cache; busca de novo pra garantir
        df['data'] = pd.to_datetime(df['data'])
        return df

    def salvar(self, cod_municipio, df_clima):
        if df_clima is None or df_clima.empty:
            return
        registros = [
            (cod_municipio, linha['data'].strftime('%Y-%m-%d'), linha['precipitacao'], linha['temperatura_max'])
            for _, linha in df_clima.iterrows()
        ]
        with sqlite3.connect(self.db_path) as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO clima_diario (cod_municipio, data, precipitacao, temperatura_max) "
                "VALUES (?, ?, ?, ?)", registros
            )


def buscar_dados_climaticos_lote(df_municipios, data_inicio, data_fim, tamanho_lote=50, gerenciador_clima=None):
    """Busca precipitação e temperatura máxima diárias para vários municípios de uma vez.
    Consulta o cache local primeiro e só chama a Open-Meteo para o que falta —
    então, se uma execução for interrompida por rate limit (429), a próxima
    retoma de onde parou em vez de repetir os municípios já coletados.
    Retorna um dicionário cod_municipio -> DataFrame diário."""
    cache = gerenciador_clima or GerenciadorClimaDiario()
    resultado = {}

    pendentes = []
    for _, linha in df_municipios.iterrows():
        cache_hit = cache.obter(linha['cod_municipio'], data_inicio, data_fim)
        if cache_hit is not None:
            resultado[linha['cod_municipio']] = cache_hit
        else:
            pendentes.append(linha)

    if not pendentes:
        return resultado

    df_pendentes = pd.DataFrame(pendentes).reset_index(drop=True)
    print(f"Clima: {len(resultado)} município(s) já em cache, {len(df_pendentes)} a buscar na Open-Meteo.")

    for inicio in range(0, len(df_pendentes), tamanho_lote):
        lote = df_pendentes.iloc[inicio:inicio + tamanho_lote]
        params = {
            "latitude": ",".join(lote['latitude'].astype(str)),
            "longitude": ",".join(lote['longitude'].astype(str)),
            "start_date": data_inicio, "end_date": data_fim,
            "daily": "precipitation_sum,temperature_2m_max",
            "timezone": "America/Fortaleza"
        }
        # max_retries_429 alto de propósito: um lote com 50 localidades x anos de
        # histórico é uma requisição "pesada" pra cota da Open-Meteo, então tomar
        # 429 aqui é esperado — vale esperar minutos em vez de desistir rápido.
        dados = requisitar_json("https://archive-api.open-meteo.com/v1/archive", params=params,
                                 timeout=60, max_retries_429=6)
        if not dados:
            print(f"Lote de clima [{inicio}:{inicio + tamanho_lote}] falhou — será tentado numa próxima execução (já está fora do cache).")
            continue

        respostas = dados if isinstance(dados, list) else [dados]
        for cod_mun, item in zip(lote['cod_municipio'], respostas):
            diario = item.get("daily", {})
            if diario:
                df_clima = pd.DataFrame({
                    'data': pd.to_datetime(diario.get('time', [])),
                    'precipitacao': pd.to_numeric(diario.get('precipitation_sum', []), errors='coerce'),
                    'temperatura_max': pd.to_numeric(diario.get('temperature_2m_max', []), errors='coerce'),
                })
                resultado[cod_mun] = df_clima
                cache.salvar(cod_mun, df_clima)  # grava assim que chega, não só no fim
        time.sleep(0.5)
    return resultado


def definir_periodo_safra(tipo="quadra_chuvosa"):
    periodos = {"ano_civil": (1, 12), "quadra_chuvosa": (2, 5), "outono": (3, 5), "inverno": (6, 8)}
    return periodos.get(tipo, (1, 12))


def agregar_chuva_safra(df_chuva, anos, mes_inicio=2, mes_fim=5):
    """Soma a chuva e tira a média da temperatura por safra, sem contar o mesmo dia duas vezes."""
    if df_chuva.empty:
        return pd.DataFrame(columns=['ano', 'chuva_acumulada', 'temperatura_media'])

    df = df_chuva.drop_duplicates(subset='data').copy()
    df['ano'], df['mes'] = df['data'].dt.year, df['data'].dt.month
    mascara = ((df['mes'] >= mes_inicio) & (df['mes'] <= mes_fim)) if mes_inicio <= mes_fim \
        else ((df['mes'] >= mes_inicio) | (df['mes'] <= mes_fim))

    df_periodo = df[mascara & df['ano'].isin(anos)]
    return df_periodo.groupby('ano').agg(
        chuva_acumulada=('precipitacao', 'sum'),
        temperatura_media=('temperatura_max', 'mean')
    ).reset_index()
