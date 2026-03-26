from datetime import datetime

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from .db import find_duplicate, insert_invoice, list_invoices
from .models import APIMessage, InvoiceCreate, InvoiceExtractionResponse, InvoiceInDB
from .services.llm_service import extract_invoice_fields
from .services.ocr_service import extract_text_from_image

app = FastAPI(title="Invoice Processing API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=APIMessage)
def health_check() -> APIMessage:
    return APIMessage(message="API is running")


@app.get("/invoices", response_model=list[InvoiceInDB])
def get_invoices(limit: int = 20) -> list[InvoiceInDB]:
    try:
        return list_invoices(limit=limit)
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="MongoDB is not available") from exc


@app.post("/extract", response_model=InvoiceExtractionResponse)
async def extract_invoice(file: UploadFile = File(...)) -> InvoiceExtractionResponse:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        raw_text = extract_text_from_image(image_bytes)
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not raw_text:
        raise HTTPException(status_code=422, detail="Could not extract text from invoice")

    extracted = extract_invoice_fields(raw_text)

    try:
        invoice_date = datetime.strptime(extracted.date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid date extracted") from exc

    try:
        duplicate = find_duplicate(extracted.vendor_name, extracted.amount, invoice_date)
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="MongoDB is not available") from exc

    if duplicate:
        return InvoiceExtractionResponse(invoice=duplicate)

    new_invoice = InvoiceCreate(
        vendor_name=extracted.vendor_name,
        amount=extracted.amount,
        date=invoice_date,
        raw_text=raw_text,
        source_filename=file.filename,
    )
    try:
        saved = insert_invoice(new_invoice)
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="MongoDB is not available") from exc

    return InvoiceExtractionResponse(invoice=saved)
