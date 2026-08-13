from app.schemas.request import AnaliseRequest
from app.services.analise_service import filtrar_recorte


def recorte(df, request: AnaliseRequest, produto_cod):
    """PRODUTOR: exatamente um município (já validado no schema)."""
    return filtrar_recorte(df, produto_cod=produto_cod, municipios=request.municipios,
                            ano_de=request.de, ano_ate=request.ate)
