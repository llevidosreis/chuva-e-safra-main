from fastapi import FastAPI

from app.api.analises import router as analises_router

app = FastAPI(
    title="Chuva & Safra — Serviço de Análises",
    description="Endpoint único de análises cruzando produção agrícola (IBGE) e clima (Open-Meteo) para o Ceará.",
    version="1.0.0",
)

app.include_router(analises_router)
