from app.schemas.request import AnaliseRequest
from app.services.analise_service import filtrar_recorte


def recorte(df, request: AnaliseRequest, produto_cod):
    """GESTOR: visão estadual — UF já validada no schema, base já é só do Ceará."""
    return filtrar_recorte(df, produto_cod=produto_cod, municipios=None,
                            ano_de=request.de, ano_ate=request.ate)
