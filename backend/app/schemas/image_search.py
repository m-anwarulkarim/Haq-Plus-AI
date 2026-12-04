from pydantic import BaseModel


class IndexResultOut(BaseModel):
    indexed: int
    failed: int
    remaining: int


class IndexStatusOut(BaseModel):
    indexed: int
    pending: int
    failed_or_without_image: int
