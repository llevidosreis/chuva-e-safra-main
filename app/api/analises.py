from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from app.schemas.request import AnaliseRequest, PerfilEnum
from app.schemas.response import AnaliseResponse
from app.services.analise_service import montar_resposta_analise

router = APIRouter()


@router.get("/analises", response_model=AnaliseResponse, tags=["Análises"])
def obter_analises(
    perfil: PerfilEnum = Query(..., description="PRODUTOR, TECNICO ou GESTOR."),
    cultura: str = Query(..., description="Cultura consultada, ex.: 'milho'."),
    de: int = Query(..., description="Ano inicial do período."),
    ate: int = Query(..., description="Ano final do período."),
    municipios: Optional[str] = Query(
        None, description="Códigos IBGE separados por vírgula. Obrigatório para PRODUTOR/TECNICO."
    ),
    uf: Optional[str] = Query(None, description="Sigla da UF. Obrigatório para GESTOR."),
):
    municipios_lista = None
    if municipios:
        try:
            municipios_lista = [int(m.strip()) for m in municipios.split(",") if m.strip()]
        except ValueError:
            raise HTTPException(status_code=422, detail="'municipios' deve ser uma lista de códigos IBGE inteiros separados por vírgula.")

    try:
        request = AnaliseRequest(perfil=perfil, cultura=cultura, de=de, ate=ate, municipios=municipios_lista, uf=uf)
    except Exception as erro:
        raise HTTPException(status_code=422, detail=str(erro))

    try:
        resposta = montar_resposta_analise(request)
    except ValueError as erro:
        raise HTTPException(status_code=422, detail=str(erro))
    except Exception:
        raise HTTPException(status_code=500, detail="Erro interno ao processar a análise.")

    return JSONResponse(content=resposta)
