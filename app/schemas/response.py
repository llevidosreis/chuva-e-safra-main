from typing import Any, Dict, List

from pydantic import BaseModel


class GraficoResponse(BaseModel):
    codigo: str
    titulo: str
    figura: Dict[str, Any]


class AnaliseResponse(BaseModel):
    perfil: str
    filtros: Dict[str, Any]
    kpis: Dict[str, Any]
    insights: List[str]
    graficos: List[GraficoResponse]
    dados: List[Dict[str, Any]]
    qualidade_dados: Dict[str, Any]
