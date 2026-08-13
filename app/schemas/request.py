from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.config import UF_SUPORTADA


class PerfilEnum(str, Enum):
    PRODUTOR = "PRODUTOR"
    TECNICO = "TECNICO"
    GESTOR = "GESTOR"


class AnaliseRequest(BaseModel):
    perfil: PerfilEnum = Field(..., description="Tipo de análise: PRODUTOR, TECNICO ou GESTOR.")
    cultura: str = Field(..., description="Cultura consultada (slug ou nome), ex.: 'milho'.")
    de: int = Field(..., description="Ano inicial do período.")
    ate: int = Field(..., description="Ano final do período.")
    municipios: Optional[List[int]] = Field(
        default=None, description="Códigos IBGE. Produtor: exatamente um. Técnico: um ou vários."
    )
    uf: Optional[str] = Field(default=None, description="Sigla da UF (apenas para GESTOR).")

    @field_validator("de", "ate")
    @classmethod
    def ano_plausivel(cls, valor):
        if valor < 2000 or valor > 2100:
            raise ValueError("ano fora de um intervalo plausível (2000-2100).")
        return valor

    @model_validator(mode="after")
    def validar_regras_de_negocio(self):
        if self.de > self.ate:
            raise ValueError(f"'de' ({self.de}) não pode ser maior que 'ate' ({self.ate}).")

        if self.perfil == PerfilEnum.PRODUTOR:
            if not self.municipios or len(self.municipios) != 1:
                raise ValueError("perfil PRODUTOR exige exatamente um código em 'municipios'.")
        elif self.perfil == PerfilEnum.TECNICO:
            if not self.municipios or len(self.municipios) < 1:
                raise ValueError("perfil TECNICO exige um ou mais códigos em 'municipios'.")
        elif self.perfil == PerfilEnum.GESTOR:
            if not self.uf:
                raise ValueError("perfil GESTOR exige o parâmetro 'uf'.")
            if self.uf.strip().upper() != UF_SUPORTADA:
                raise ValueError(f"UF '{self.uf}' não suportada nesta base — apenas '{UF_SUPORTADA}' está disponível.")
        return self
