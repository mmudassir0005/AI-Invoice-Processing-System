from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class InvoiceExtractedData(BaseModel):
    vendor_name: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0)
    date: date
    raw_text: str


class InvoiceCreate(InvoiceExtractedData):
    source_filename: Optional[str] = None


class InvoiceInDB(InvoiceExtractedData):
    id: str
    source_filename: Optional[str] = None
    created_at: datetime


class APIMessage(BaseModel):
    message: str


class InvoiceExtractionResponse(BaseModel):
    invoice: InvoiceInDB


class InvoiceLLMOutput(BaseModel):
    vendor_name: str
    amount: float
    date: str

    @field_validator("vendor_name")
    @classmethod
    def validate_vendor_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("vendor_name cannot be empty")
        return cleaned
