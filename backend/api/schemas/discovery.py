from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl


class FacetItem(BaseModel):
    name: str
    count: int = Field(ge=0)


class FacetsListResponse(BaseModel):
    items: list[FacetItem]


class PublicCommunity(BaseModel):
    name: str
    url: HttpUrl
    description: str | None
