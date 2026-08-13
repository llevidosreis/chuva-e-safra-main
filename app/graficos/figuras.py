import json

import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.utils import PlotlyJSONEncoder

from app.core.config import BRAND, CORES_RISCO, PERFIS_CONFIG, PRODUTOS_NOME
from app.services.analise_service import filtrar_recorte


def _formatar_periodo(anos):
    if len(anos) == 1:
        return f"Safra {anos[0]}"
    return f"Safras {min(anos)}–{max(anos)}"


def _formatar_filtros(produto_cod=None, municipios=None, ano_de=None, ano_ate=None):
    filtros = {}
    if produto_cod is not None:
        filtros["cultura"] = PRODUTOS_NOME.get(produto_cod, f"Cód. {produto_cod}")
    else:
        filtros["cultura"] = "Todas as culturas"

    if municipios is not None and len(municipios) > 0:
        if len(municipios) == 1:
            filtros["municipio"] = f"Município {municipios[0]}"
        else:
            filtros["municipio"] = f"{len(municipios)} municípios selecionados"
    else:
        filtros["municipio"] = "Todos os municípios"

    anos = [a for a in [ano_de, ano_ate] if a is not None]
    filtros["periodo"] = _formatar_periodo(list(range(min(anos), max(anos) + 1))) if anos else "Todos os períodos"

    return filtros


def _aplicar_tema_figura(fig, perfil, altura):
    cfg = PERFIS_CONFIG[perfil]
    fig.update_layout(
        template="plotly_white",
        height=altura,
        font=dict(family=BRAND["fonte_corpo"], size=13, color=BRAND["cores"]["azul_petroleo"]),
        title_font=dict(family=BRAND["fonte_titulo"], size=18 if perfil == "gestor" else 16),
        paper_bgcolor="white",
        plot_bgcolor=cfg["cor_fundo"],
        legend=dict(
            orientation="h", yanchor="bottom", y=-0.25, xanchor="center", x=0.5,
            bgcolor="rgba(255,255,255,0.8)", bordercolor=BRAND["cores"]["azul_petroleo"], borderwidth=1
        ),
        margin=dict(l=60, r=40, t=80, b=80),
        colorway=[cfg["cor_destaque"], BRAND["cores"]["azul_petroleo"], BRAND["cores"]["verde_claro"]],
    )
    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor="rgba(0,0,0,0.05)")
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor="rgba(0,0,0,0.05)")
    return fig


def grafico_dispersao(
    df, perfil="tecnico", produto_cod=None, municipios=None,
    ano_de=None, ano_ate=None, cor_por="risco", mostrar_tendencia=None,
):
    cfg = PERFIS_CONFIG[perfil]
    filtros = _formatar_filtros(produto_cod, municipios, ano_de, ano_ate)

    df_disp = filtrar_recorte(df, produto_cod, municipios, ano_de, ano_ate)
    df_disp = df_disp.dropna(subset=["chuva_acumulada", "produtividade"])

    if df_disp.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="Sem dados disponíveis para os filtros selecionados.",
            xref="paper", yref="paper", showarrow=False,
            font=dict(size=16, color="gray")
        )
        return _aplicar_tema_figura(fig, perfil, cfg["altura"])

    corr = df_disp["chuva_acumulada"].corr(df_disp["produtividade"])
    z = np.polyfit(df_disp["chuva_acumulada"], df_disp["produtividade"], 1)
    p = np.poly1d(z)

    if cor_por == "risco":
        cor_col, cor_map, cat_orders = "risco", CORES_RISCO, {"risco": ["Baixo", "Médio", "Alto", "Sem dado"]}
    elif cor_por == "ano":
        cor_col, cor_map, cat_orders = "ano", None, None
    else:
        df_disp = df_disp.copy()
        df_disp["produto_nome"] = df_disp["produto_cod"].map(PRODUTOS_NOME)
        cor_col, cor_map, cat_orders = "produto_nome", px.colors.qualitative.Set2, None

    if perfil == "produtor":
        hover = "<b>%{customdata[0]}</b><br>Safra: %{customdata[1]}<br>Chuva: %{x:.0f} mm<br>Produtividade: %{y:.0f} kg/ha<extra></extra>"
        custom = df_disp[["nome_municipio", "ano"]].values
    elif perfil == "tecnico":
        hover = "<b>%{customdata[0]}</b> (%{customdata[1]})<br>Ano: %{customdata[2]}<br>Chuva: %{x:.1f} mm<br>Produtividade: %{y:.1f} kg/ha<br>Risco: %{customdata[3]}<extra></extra>"
        custom = df_disp[["nome_municipio", "produto_cod", "ano", "risco"]].values
    else:
        hover = "<b>%{customdata[0]}</b><br>Ano: %{customdata[1]}<br>Chuva: %{x:.0f} mm<br>Produtividade: %{y:.0f} kg/ha<extra></extra>"
        custom = df_disp[["nome_municipio", "ano"]].values

    fig = px.scatter(
        df_disp, x="chuva_acumulada", y="produtividade",
        color=cor_col,
        color_discrete_map=cor_map if isinstance(cor_map, dict) else None,
        color_continuous_scale=[BRAND["cores"]["creme"], BRAND["cores"]["azul"]] if cor_por == "ano" else None,
        category_orders=cat_orders,
        opacity=0.75,
        labels={
            "chuva_acumulada": "Chuva acumulada na quadra (mm)",
            "produtividade": "Produtividade (kg/ha)",
            "risco": "Nível de Risco",
            "produto_nome": "Cultura",
        },
    )
    fig.update_traces(customdata=custom, hovertemplate=hover)

    if (mostrar_tendencia if mostrar_tendencia is not None else cfg["mostrar_tendencia"]):
        x_trend = np.linspace(df_disp["chuva_acumulada"].min(), df_disp["chuva_acumulada"].max(), 100)
        y_trend = p(x_trend)
        eq_text = f"y = {z[0]:.2f}x + {z[1]:.2f}" if cfg["mostrar_equacao"] else "Tendência linear"
        fig.add_trace(go.Scatter(
            x=x_trend, y=y_trend, mode="lines",
            name=f"{eq_text} (r={corr:.3f})",
            line=dict(color=BRAND["cores"]["azul_petroleo"], dash="dash", width=2),
            hoverinfo="skip",
        ))

    if perfil == "produtor":
        titulo = f"{cfg['titulo_prefixo']}: Chuva vs Produtividade<br><sup>{filtros['cultura']} — {filtros['municipio']} | {filtros['periodo']}</sup>"
    elif perfil == "tecnico":
        titulo = f"{cfg['titulo_prefixo']}: Dispersão Chuva × Produtividade<br><sup>{filtros['cultura']} | {filtros['municipio']} | {filtros['periodo']} | r = {corr:.3f}</sup>"
    else:
        titulo = f"{cfg['titulo_prefixo']}: Relação Chuva × Produtividade<br><sup>{filtros['cultura']} | {filtros['periodo']}</sup>"

    fig.update_layout(title=dict(text=titulo, x=0.02, xanchor="left"))
    return _aplicar_tema_figura(fig, perfil, cfg["altura"])


def grafico_evolucao(
    df, perfil="tecnico", produto_cod=None, municipios=None,
    ano_de=None, ano_ate=None, metricas=None,
):
    cfg = PERFIS_CONFIG[perfil]
    filtros = _formatar_filtros(produto_cod, municipios, ano_de, ano_ate)
    df_ev = filtrar_recorte(df, produto_cod, municipios, ano_de, ano_ate)

    if metricas is None:
        metricas = ["produtividade", "chuva_acumulada"] if perfil == "tecnico" else ["produtividade"]

    agg_dict = {}
    if "produtividade" in metricas:
        agg_dict["produtividade_media"] = ("produtividade", "mean")
    if "chuva_acumulada" in metricas:
        agg_dict["chuva_media"] = ("chuva_acumulada", "mean")

    df_hist = df_ev.groupby("ano", as_index=False).agg(**agg_dict).sort_values("ano")

    if df_hist.empty:
        fig = go.Figure()
        fig.add_annotation(text="Sem dados para o período selecionado.", xref="paper", yref="paper", showarrow=False)
        return _aplicar_tema_figura(fig, perfil, cfg["altura"])

    fig = go.Figure()

    if "produtividade_media" in df_hist.columns:
        fig.add_trace(go.Scatter(
            x=df_hist["ano"], y=df_hist["produtividade_media"],
            mode="lines+markers", name="Produtividade média (kg/ha)",
            line=dict(color=cfg["cor_destaque"], width=3),
            marker=dict(size=10, symbol="diamond"),
            hovertemplate="Ano: %{x}<br>Produtividade: %{y:.1f} kg/ha<extra></extra>",
        ))

    if "chuva_media" in df_hist.columns:
        fig.add_trace(go.Scatter(
            x=df_hist["ano"], y=df_hist["chuva_media"],
            mode="lines+markers", name="Chuva média (mm)",
            line=dict(color=BRAND["cores"]["azul_petroleo"], width=3, dash="dot"),
            marker=dict(size=10, symbol="circle"),
            yaxis="y2",
            hovertemplate="Ano: %{x}<br>Chuva: %{y:.1f} mm<extra></extra>",
        ))

    layout_updates = dict(
        xaxis=dict(title="Ano safra", dtick=1),
        yaxis=dict(title="Produtividade (kg/ha)", side="left"),
    )
    if "chuva_media" in df_hist.columns:
        layout_updates["yaxis2"] = dict(title="Chuva acumulada (mm)", overlaying="y", side="right", showgrid=False)
    fig.update_layout(**layout_updates)

    if perfil == "produtor":
        titulo = f"Como foi minha produtividade ao longo dos anos<br><sup>{filtros['cultura']} — {filtros['municipio']} | {filtros['periodo']}</sup>"
    elif perfil == "tecnico":
        titulo = f"Evolução Temporal: Produtividade e Precipitação<br><sup>{filtros['cultura']} | {filtros['municipio']} | {filtros['periodo']}</sup>"
    else:
        titulo = f"Evolução Regional da Produtividade<br><sup>{filtros['cultura']} | {filtros['periodo']}</sup>"

    fig.update_layout(title=dict(text=titulo, x=0.02, xanchor="left"))
    return _aplicar_tema_figura(fig, perfil, cfg["altura"])


def grafico_ranking(
    df, perfil="gestor", produto_cod=None, municipios=None,
    ano_de=None, ano_ate=None, top_n=15, ordem="maiores",
):
    cfg = PERFIS_CONFIG[perfil]
    filtros = _formatar_filtros(produto_cod, municipios, ano_de, ano_ate)
    df_rank = filtrar_recorte(df, produto_cod, municipios, ano_de, ano_ate)

    ranking = df_rank.groupby(["cod_municipio", "nome_municipio"], as_index=False).agg(
        produtividade_media=("produtividade", "mean"),
        chuva_media=("chuva_acumulada", "mean"),
        observacoes=("produtividade", "count"),
    )
    ranking = ranking.dropna(subset=["produtividade_media"])

    if ranking.empty:
        fig = go.Figure()
        fig.add_annotation(text="Sem dados para ranquear.", xref="paper", yref="paper", showarrow=False)
        return _aplicar_tema_figura(fig, perfil, cfg["altura"])

    ranking = ranking.sort_values("produtividade_media", ascending=(ordem == "menores"))
    ranking = ranking.tail(top_n) if ordem == "maiores" else ranking.head(top_n)
    ranking = ranking.sort_values("produtividade_media", ascending=True)

    mediana_chuva = df_rank["chuva_acumulada"].median()
    mediana_prod = df_rank["produtividade"].median()

    def cor_barra(row):
        prod_baixa = row["produtividade_media"] < mediana_prod
        chuva_baixa = row["chuva_media"] < mediana_chuva
        if prod_baixa and chuva_baixa:
            return CORES_RISCO["Alto"]
        if prod_baixa or chuva_baixa:
            return CORES_RISCO["Médio"]
        return CORES_RISCO["Baixo"]

    ranking = ranking.copy()
    ranking["cor"] = ranking.apply(cor_barra, axis=1)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=ranking["nome_municipio"], x=ranking["produtividade_media"], orientation="h",
        marker_color=ranking["cor"],
        text=ranking["produtividade_media"].round(1), textposition="outside",
        hovertemplate="<b>%{y}</b><br>Produtividade média: %{x:.1f} kg/ha<br>Observações: %{customdata[0]}<extra></extra>",
        customdata=ranking[["observacoes"]].values,
    ))

    if perfil == "produtor":
        titulo = f"Onde minha produtividade se destaca<br><sup>{filtros['cultura']} | {filtros['periodo']}</sup>"
    elif perfil == "tecnico":
        titulo = f"Ranking Técnico de Produtividade<br><sup>{filtros['cultura']} | {filtros['periodo']} | Top {top_n}</sup>"
    else:
        titulo = f"Ranking Regional de Produtividade<br><sup>{filtros['cultura']} | {filtros['periodo']} | Top {top_n}</sup>"

    fig.update_layout(
        title=dict(text=titulo, x=0.02, xanchor="left"),
        xaxis_title="Produtividade média (kg/ha)", yaxis_title="", barmode="group",
    )
    return _aplicar_tema_figura(fig, perfil, cfg["altura"])


def figura_para_json(fig, indent=2):
    return json.dumps({
        "data": fig.to_dict()["data"],
        "layout": fig.to_dict()["layout"],
    }, cls=PlotlyJSONEncoder, indent=indent, ensure_ascii=False)


def figura_para_dict(fig):
    """Versão em dict (não string) do par data/layout — usada diretamente pela API."""
    bruto = json.loads(figura_para_json(fig, indent=None))
    return bruto


def salvar_figura_json(fig, caminho, indent=2):
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(figura_para_json(fig, indent=indent))


def gerar_dashboard_perfil(
    df, perfil, produto_cod=None, municipios=None, ano_de=None, ano_ate=None,
):
    figuras = {}

    figuras["dispersao"] = grafico_dispersao(df, perfil=perfil, produto_cod=produto_cod,
                                              municipios=municipios, ano_de=ano_de, ano_ate=ano_ate)

    metricas = ["produtividade", "chuva_acumulada"] if perfil == "tecnico" else ["produtividade"]
    figuras["evolucao"] = grafico_evolucao(df, perfil=perfil, produto_cod=produto_cod,
                                            municipios=municipios, ano_de=ano_de, ano_ate=ano_ate, metricas=metricas)

    top_n = 10 if perfil == "produtor" else (20 if perfil == "gestor" else 15)
    figuras["ranking"] = grafico_ranking(df, perfil=perfil, produto_cod=produto_cod,
                                          municipios=municipios, ano_de=ano_de, ano_ate=ano_ate, top_n=top_n)

    return figuras
