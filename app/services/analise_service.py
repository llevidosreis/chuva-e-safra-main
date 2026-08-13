from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.core.config import PRODUTOS_NOME
from app.core.sanitize import sanitizar_para_json
from app.repositories.base_repository import obter_base_tratada
from app.schemas.request import AnaliseRequest, PerfilEnum
from pipeline.coleta_meteo import normalizar_nome

CULTURA_SLUG_PARA_COD = {normalizar_nome(nome): cod for cod, nome in PRODUTOS_NOME.items()}
CULTURA_SLUG_PARA_COD["coco"] = 2727
CULTURA_SLUG_PARA_COD["coco da baia"] = 2727


def resolver_produto_cod(cultura: str) -> Optional[int]:
    """Converte o texto de cultura recebido na query em produto_cod. None se não reconhecida."""
    return CULTURA_SLUG_PARA_COD.get(normalizar_nome(cultura))


def filtrar_recorte(df, produto_cod=None, municipios=None, ano_de=None, ano_ate=None):
    recorte = df.copy()

    if produto_cod is not None:
        recorte = recorte[recorte["produto_cod"] == produto_cod]

    if municipios is not None:
        recorte = recorte[recorte["cod_municipio"].isin(municipios)]

    if ano_de is not None:
        recorte = recorte[recorte["ano"] >= ano_de]

    if ano_ate is not None:
        recorte = recorte[recorte["ano"] <= ano_ate]

    return recorte


def preparar_dispersao(df):
    dispersao = (
        df[[
            "cod_municipio", "nome_municipio", "ano",
            "produto_cod", "chuva_acumulada", "produtividade",
        ]]
        .dropna(subset=["chuva_acumulada", "produtividade"])
        .copy()
    )
    return dispersao


def calcular_correlacao(df_dispersao):
    dados = df_dispersao.dropna(subset=["chuva_acumulada", "produtividade"])
    correlacao = dados["chuva_acumulada"].corr(dados["produtividade"]) if len(dados) >= 2 else np.nan
    return {
        "correlacao": None if pd.isna(correlacao) else float(correlacao),
        "observacoes": len(dados),
    }


def calcular_qualidade_dados(df):
    total = len(df)
    com_clima = int(df["chuva_acumulada"].notna().sum())
    com_produtividade = int(df["produtividade"].notna().sum())
    cobertura = round(100 * com_clima / total, 1) if total else 0.0

    return {
        "total_registros": total,
        "registros_com_clima": com_clima,
        "registros_com_produtividade": com_produtividade,
        "cobertura_climatica_pct": cobertura,
    }


def gerar_kpis(df):
    df_disp = preparar_dispersao(df)
    correlacao = calcular_correlacao(df_disp)

    prod_media = df["produtividade"].mean()
    chuva_media = df["chuva_acumulada"].mean()

    corr = correlacao["correlacao"]
    corr = None if corr is None else round(corr, 3)

    return {
        "total_municipios": int(df["cod_municipio"].nunique()),
        "total_culturas": int(df["produto_cod"].nunique()),
        "periodos": int(df["ano"].nunique()),
        "produtividade_media": None if pd.isna(prod_media) else round(prod_media, 2),
        "chuva_media": None if pd.isna(chuva_media) else round(chuva_media, 2),
        "correlacao": corr,
        "observacoes": int(correlacao["observacoes"]),
    }


def gerar_insights(kpis: dict, qualidade: dict, perfil: PerfilEnum) -> List[str]:
    insights = []

    corr = kpis.get("correlacao")
    obs = kpis.get("observacoes", 0)
    if corr is None or obs < 5:
        insights.append(
            "Observações insuficientes para avaliar a relação entre chuva e produtividade com confiança."
        )
    else:
        forca = "forte" if abs(corr) >= 0.6 else ("moderada" if abs(corr) >= 0.3 else "fraca")
        direcao = "positiva" if corr >= 0 else "negativa"
        insights.append(
            f"A relação entre chuva acumulada e produtividade é {forca} e {direcao} "
            f"(r = {corr:.2f}, com base em {obs} observação(ões))."
        )

    if qualidade["total_registros"] > 0:
        insights.append(
            f"Cobertura climática de {qualidade['cobertura_climatica_pct']}% dos registros "
            f"do recorte selecionado."
        )

    if perfil == PerfilEnum.GESTOR and kpis.get("total_municipios"):
        insights.append(
            f"O recorte cobre {kpis['total_municipios']} município(s) e {kpis.get('total_culturas', 0)} cultura(s)."
        )

    insights.append(
        "Correlação não implica causalidade: outros fatores (solo, insumos, pragas, preço) "
        "também influenciam a produtividade e não estão nesta base."
    )
    return insights


def recorte_por_perfil(df: pd.DataFrame, request: AnaliseRequest, produto_cod: Optional[int]) -> pd.DataFrame:
    from app.services import gestor, produtor, tecnico

    if request.perfil == PerfilEnum.PRODUTOR:
        return produtor.recorte(df, request, produto_cod)
    if request.perfil == PerfilEnum.TECNICO:
        return tecnico.recorte(df, request, produto_cod)
    return gestor.recorte(df, request, produto_cod)


def montar_graficos(df_recorte: pd.DataFrame, perfil: PerfilEnum, produto_cod, municipios, de, ate) -> List[dict]:
    from app.graficos.figuras import figura_para_dict, grafico_dispersao, grafico_evolucao, grafico_ranking

    perfil_str = perfil.value.lower()
    top_n = 10 if perfil == PerfilEnum.PRODUTOR else (20 if perfil == PerfilEnum.GESTOR else 15)
    metricas = ["produtividade", "chuva_acumulada"] if perfil == PerfilEnum.TECNICO else ["produtividade"]

    fig_dispersao = grafico_dispersao(df_recorte, perfil=perfil_str, produto_cod=produto_cod,
                                       municipios=municipios, ano_de=de, ano_ate=ate)
    fig_evolucao = grafico_evolucao(df_recorte, perfil=perfil_str, produto_cod=produto_cod,
                                     municipios=municipios, ano_de=de, ano_ate=ate, metricas=metricas)
    fig_ranking = grafico_ranking(df_recorte, perfil=perfil_str, produto_cod=produto_cod,
                                   municipios=municipios, ano_de=de, ano_ate=ate, top_n=top_n)

    return [
        {"codigo": "dispersao", "titulo": "Chuva × Produtividade", "figura": figura_para_dict(fig_dispersao)},
        {"codigo": "evolucao", "titulo": "Evolução Histórica", "figura": figura_para_dict(fig_evolucao)},
        {"codigo": "ranking", "titulo": "Ranking de Municípios", "figura": figura_para_dict(fig_ranking)},
    ]


def montar_resposta_analise(request: AnaliseRequest) -> Dict[str, Any]:
    """Orquestra: carrega a base tratada, aplica o recorte do perfil, calcula KPIs/gráficos/qualidade
    e devolve a estrutura de resposta única exigida pelo AD-01."""
    df = obter_base_tratada()

    produto_cod = resolver_produto_cod(request.cultura)
    if produto_cod is None:
        raise ValueError(f"Cultura '{request.cultura}' não reconhecida na base.")

    df_recorte = recorte_por_perfil(df, request, produto_cod)

    kpis = gerar_kpis(df_recorte)
    qualidade = calcular_qualidade_dados(df_recorte)
    insights = gerar_insights(kpis, qualidade, request.perfil)

    if df_recorte.empty:
        graficos = []
    else:
        graficos = montar_graficos(
            df_recorte, request.perfil, produto_cod,
            request.municipios if request.perfil != PerfilEnum.GESTOR else None,
            request.de, request.ate,
        )

    colunas_dados = [
        "cod_municipio", "nome_municipio", "ano", "produto_cod",
        "quantidade_produzida", "area_colhida", "produtividade",
        "chuva_acumulada", "temperatura_media", "risco",
    ]
    dados = df_recorte[colunas_dados].to_dict(orient="records") if not df_recorte.empty else []

    filtros = {
        "cultura": request.cultura,
        "produto_cod": produto_cod,
        "de": request.de,
        "ate": request.ate,
        "municipios": request.municipios,
        "uf": request.uf,
    }

    resposta = {
        "perfil": request.perfil.value,
        "filtros": filtros,
        "kpis": kpis,
        "insights": insights,
        "graficos": graficos,
        "dados": dados,
        "qualidade_dados": qualidade,
    }
    return sanitizar_para_json(resposta)
