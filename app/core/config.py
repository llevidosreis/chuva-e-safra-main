import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.getenv("DATA_DIR", os.path.join(BASE_DIR, "data_files"))
BASE_TRATADA_PATH = os.getenv("BASE_TRATADA_PATH", os.path.join(DATA_DIR, "producao_clima.csv"))

ANO_INICIO_COLETA = int(os.getenv("ANO_INICIO_COLETA", "2015"))
ANO_FIM_COLETA = int(os.getenv("ANO_FIM_COLETA", "2022"))

MES_INICIO_SAFRA = int(os.getenv("MES_INICIO_SAFRA", "2"))
MES_FIM_SAFRA = int(os.getenv("MES_FIM_SAFRA", "5"))

UF_SUPORTADA = os.getenv("UF_SUPORTADA", "CE")

PRODUTOS_NOME = {
    2711: "Milho", 2702: "Feijão", 2708: "Mandioca", 2692: "Arroz",
    40473: "Caju", 2720: "Banana", 2727: "Coco-da-Baía",
}

BRAND = {
    "cores": {
        "azul": "#0B6E99",
        "azul_petroleo": "#084C68",
        "verde": "#2E7D4F",
        "verde_claro": "#75B84B",
        "dourado": "#D8A024",
        "creme": "#F3E8D2",
    },
    "fonte_titulo": "Sora SemiBold, Sora, Arial, sans-serif",
    "fonte_corpo": "Inter, Arial, sans-serif",
}

PERFIS_CONFIG = {
    "produtor": {
        "titulo_prefixo": "Minha Safra",
        "subtitulo_template": "{cultura} em {municipio} — {periodo}",
        "cor_destaque": BRAND["cores"]["verde"],
        "cor_fundo": BRAND["cores"]["creme"],
        "mostrar_tendencia": True,
        "mostrar_equacao": False,
        "destaque_risco": True,
        "altura": 500,
    },
    "tecnico": {
        "titulo_prefixo": "Análise Técnica",
        "subtitulo_template": "{cultura} | {municipio} | {periodo}",
        "cor_destaque": BRAND["cores"]["azul"],
        "cor_fundo": "#EAF3F7",
        "mostrar_tendencia": True,
        "mostrar_equacao": True,
        "destaque_risco": False,
        "altura": 600,
    },
    "gestor": {
        "titulo_prefixo": "Panorama Regional",
        "subtitulo_template": "{cultura} — {periodo}",
        "cor_destaque": BRAND["cores"]["dourado"],
        "cor_fundo": BRAND["cores"]["creme"],
        "mostrar_tendencia": False,
        "mostrar_equacao": False,
        "destaque_risco": True,
        "altura": 550,
    },
}

CORES_RISCO = {
    "Baixo": BRAND["cores"]["verde"],
    "Médio": BRAND["cores"]["dourado"],
    "Alto": "#B23A2E",
    "Sem dado": "#9E9E9E",
}
