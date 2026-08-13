import json
import os
import time

import pandas as pd
import requests


def _tempo_espera_429(resposta, tentativa, espera_minima=20):
    """Calcula quanto esperar após um 429, priorizando o header Retry-After
    do servidor. Sem esse header, usa backoff exponencial com piso alto,
    porque a cota da Open-Meteo é por minuto/hora — repetir em poucos
    segundos bate na mesma parede."""
    retry_after = resposta.headers.get("Retry-After") if resposta is not None else None
    if retry_after:
        try:
            return max(float(retry_after), 1)  # confia no servidor; só evita 0s/negativo
        except ValueError:
            pass  # Retry-After pode vir como data HTTP; nesse caso cai no backoff abaixo.
    return espera_minima * (2 ** tentativa)


def requisitar_json(url, params=None, timeout=30, max_retries=3, max_retries_429=5):
    """GET com retry. Erros transitórios (timeout, 5xx, conexão) usam backoff
    curto (max_retries tentativas). 429 (rate limit) é tratado à parte, com
    orçamento de tentativas maior (max_retries_429) e espera baseada no
    header Retry-After — sem isso, repetir 3x em poucos segundos só bate na
    mesma parede, como acontecia antes.
    Retorna o JSON ou None se todas as tentativas falharem."""
    tentativas_429 = 0
    tentativa = 0
    while tentativa < max_retries:
        try:
            resposta = requests.get(url, params=params, timeout=timeout)
            if resposta.status_code == 429:
                if tentativas_429 >= max_retries_429:
                    print(f"Rate limit (429) persistente em {url.split('?')[0]}, desistindo após {tentativas_429} tentativas.")
                    return None
                espera = _tempo_espera_429(resposta, tentativas_429)
                print(f"429 (rate limit) em {url.split('?')[0]}: aguardando {espera:.0f}s (tentativa {tentativas_429 + 1}/{max_retries_429})...")
                time.sleep(espera)
                tentativas_429 += 1
                continue  # não consome o orçamento de `tentativa` normal
            resposta.raise_for_status()
            return resposta.json()
        except (requests.exceptions.RequestException, requests.exceptions.Timeout) as erro:
            print(f"Tentativa {tentativa + 1}/{max_retries} falhou ({url.split('?')[0]}): {erro}")
            time.sleep(2 * (tentativa + 1))
            tentativa += 1
    return None


def consultar_metadados_agregado(agregado, classificacao, dados_brutos_dir="dados_brutos"):
    """Busca e salva os metadados (variáveis e produtos) de um agregado do SIDRA/IBGE."""
    dados_meta = requisitar_json(f"https://servicodados.ibge.gov.br/api/v3/agregados/{agregado}/metadados")
    if not dados_meta:
        print(f"Não foi possível obter os metadados do agregado {agregado}.")
        return {}

    os.makedirs(dados_brutos_dir, exist_ok=True)
    with open(f"{dados_brutos_dir}/metadados_{agregado}_bruto.json", "w", encoding="utf-8") as f:
        json.dump(dados_meta, f, ensure_ascii=False, indent=2)

    print(f"--- Variáveis (agregado {agregado}) ---")
    for var in dados_meta.get("variaveis", []):
        print(f"{var['id']}: {var['nome']} ({var['unidade']})")

    print(f"--- Produtos (classificação {classificacao}, agregado {agregado}) ---")
    for classif in dados_meta.get("classificacoes", []):
        if classif["id"] == classificacao:
            for prod in classif.get("categorias", []):
                print(f"{prod['id']}: {prod['nome']}")
    return dados_meta


def buscar_nomes_municipios_ibge(codigo_uf=23):
    url = f"https://servicodados.ibge.gov.br/api/v1/localidades/estados/{codigo_uf}/municipios"
    dados = requisitar_json(url, timeout=20)
    return {item['id']: item['nome'] for item in dados} if dados else {}


def buscar_producao_ibge(
    agregado,
    produtos,
    classificacao,
    variaveis,
    mapa_variaveis,
    codigos_municipios,
    anos=None,
    tamanho_lote_anos=2,
    dados_brutos_dir="dados_brutos",
):
    """Coleta dados municipais da PAM/SIDRA em lotes de anos."""

    anos = anos or [str(a) for a in range(2015, 2023)]
    registros, brutos = [], []

    localidades = ",".join(map(str, codigos_municipios))

    for inicio in range(0, len(anos), tamanho_lote_anos):
        lote_anos = anos[inicio:inicio + tamanho_lote_anos]

        url = (
            f"https://servicodados.ibge.gov.br/api/v3/agregados/{agregado}"
            f"/periodos/{'|'.join(lote_anos)}"
            f"/variaveis/{'|'.join(map(str, variaveis))}"
            f"?localidades=N6[{localidades}]"
            f"&classificacao={classificacao}[{','.join(map(str, produtos))}]"
        )

        print(f"Consultando agregado {agregado}, anos {lote_anos}...")
        dados = requisitar_json(url, timeout=90)

        if not dados:
            print(f"Lote {lote_anos} falhou para o agregado {agregado}.")
            continue

        brutos.append(dados)

        for bloco in dados:
            variavel_id = int(bloco.get("id"))

            for res_item in bloco.get("resultados", []):
                produto_id = None

                for classif in res_item.get("classificacoes", []):
                    if str(classif.get("id")) == str(classificacao):
                        categoria = classif.get("categoria") or {}
                        if categoria:
                            produto_id = int(next(iter(categoria)))

                for serie in res_item.get("series", []):
                    cod_mun = serie.get("localidade", {}).get("id")

                    for ano_str, valor in serie.get("serie", {}).items():
                        if cod_mun and produto_id and valor not in (None, "-", "...", "x", ".."):
                            try:
                                registros.append({
                                    "cod_municipio": int(cod_mun),
                                    "ano": int(ano_str),
                                    "produto_cod": produto_id,
                                    "variavel_cod": variavel_id,
                                    "valor": float(valor),
                                })
                            except ValueError:
                                pass

    os.makedirs(dados_brutos_dir, exist_ok=True)
    with open(f"{dados_brutos_dir}/producao_{agregado}_bruto.json", "w", encoding="utf-8") as f:
        json.dump(brutos, f, ensure_ascii=False, indent=2)

    if not registros:
        return pd.DataFrame()

    df = pd.DataFrame(registros)

    df_pivot = (
        df.pivot_table(
            index=["cod_municipio", "ano", "produto_cod"],
            columns="variavel_cod",
            values="valor",
            aggfunc="first",
        )
        .reset_index()
    )

    df_pivot.rename(columns=mapa_variaveis, inplace=True)

    for coluna in mapa_variaveis.values():
        if coluna not in df_pivot.columns:
            df_pivot[coluna] = 0.0

    df_pivot["agregado"] = agregado
    return df_pivot
