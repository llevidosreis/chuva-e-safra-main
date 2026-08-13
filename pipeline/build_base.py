import os

import pandas as pd

from pipeline.coleta_ibge import buscar_nomes_municipios_ibge, buscar_producao_ibge
from pipeline.coleta_meteo import (
    GerenciadorCoordenadas,
    agregar_chuva_safra,
    buscar_dados_climaticos_lote,
    definir_periodo_safra,
)
from pipeline.merge import realizar_merge
from pipeline.tratamento import calcular_produtividade, calcular_risco, limpar_chuva, limpar_coordenadas, limpar_producao

from app.core.config import ANO_FIM_COLETA, ANO_INICIO_COLETA, BASE_TRATADA_PATH, DATA_DIR, MES_FIM_SAFRA, MES_INICIO_SAFRA


def executar_pipeline():
    """Roda o pipeline completo (coleta -> tratamento -> merge -> indicadores) e grava a
    base tratada em BASE_TRATADA_PATH. Não é executado em tempo de requisição da API."""
    os.makedirs(DATA_DIR, exist_ok=True)
    anos_coleta = [str(a) for a in range(ANO_INICIO_COLETA, ANO_FIM_COLETA + 1)]
    anos_analise = list(range(ANO_INICIO_COLETA, ANO_FIM_COLETA + 1))

    municipios_ce = buscar_nomes_municipios_ibge(23)
    codigos_ce = list(municipios_ce.keys())

    df_prod_1612 = buscar_producao_ibge(
        agregado=1612, produtos=["2711", "2702", "2708", "2692"], classificacao=81,
        variaveis=["109", "216", "214"],
        mapa_variaveis={109: "area_plantada", 216: "area_colhida", 214: "quantidade_produzida"},
        codigos_municipios=codigos_ce, anos=anos_coleta,
    )
    df_prod_1613 = buscar_producao_ibge(
        agregado=1613, produtos=["40473", "2720", "2727"], classificacao=82,
        variaveis=["2313", "216", "214"],
        mapa_variaveis={2313: "area_destinada_colheita", 216: "area_colhida", 214: "quantidade_produzida"},
        codigos_municipios=codigos_ce, anos=anos_coleta,
    )
    if "area_destinada_colheita" in df_prod_1613.columns:
        df_prod_1613 = df_prod_1613.rename(columns={"area_destinada_colheita": "area_plantada"})

    df_producao = pd.concat([df_prod_1612, df_prod_1613], ignore_index=True)
    if df_producao.empty:
        raise RuntimeError("Nenhum dado de produção foi coletado.")
    df_producao["nome_municipio"] = df_producao["cod_municipio"].map(municipios_ce)

    gerenciador_coord = GerenciadorCoordenadas(db_path=os.path.join(DATA_DIR, "municipio_coordenada.db"))
    lista_coordenadas = [
        {"cod_municipio": cod, "nome": nome,
         **(gerenciador_coord.obter_ou_buscar(cod, nome) or {'latitude': None, 'longitude': None})}
        for cod, nome in municipios_ce.items()
    ]
    df_coordenadas = pd.DataFrame(lista_coordenadas)

    mes_ini, mes_fim = definir_periodo_safra("quadra_chuvosa")
    mes_ini = MES_INICIO_SAFRA or mes_ini
    mes_fim = MES_FIM_SAFRA or mes_fim
    municipios_validos = df_coordenadas.dropna(subset=['latitude', 'longitude'])
    clima_por_municipio = buscar_dados_climaticos_lote(
        municipios_validos, f"{anos_analise[0]}-01-01", f"{anos_analise[-1]}-12-31"
    )

    blocos_chuva = []
    for _, linha in municipios_validos.iterrows():
        df_clima = clima_por_municipio.get(linha['cod_municipio'], pd.DataFrame())
        df_agregado = agregar_chuva_safra(df_clima, anos_analise, mes_ini, mes_fim)
        df_agregado['cod_municipio'] = linha['cod_municipio']
        blocos_chuva.append(df_agregado)

    df_chuva_safra = pd.concat(blocos_chuva, ignore_index=True) if blocos_chuva else \
        pd.DataFrame(columns=['ano', 'chuva_acumulada', 'temperatura_media', 'cod_municipio'])

    df_producao = limpar_producao(df_producao)
    df_coordenadas = limpar_coordenadas(df_coordenadas)
    df_chuva_safra = limpar_chuva(df_chuva_safra)

    df_merge = realizar_merge(df_producao, df_coordenadas, df_chuva_safra)
    df_merge = calcular_produtividade(df_merge)
    df_merge = calcular_risco(df_merge)

    df_merge.to_csv(BASE_TRATADA_PATH, index=False, encoding="utf-8")
    print(f"Base tratada gravada em {BASE_TRATADA_PATH} ({len(df_merge)} linhas).")
    return df_merge


if __name__ == "__main__":
    executar_pipeline()
