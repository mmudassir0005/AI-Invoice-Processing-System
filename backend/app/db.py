import os
import json
from pathlib import Path
from datetime import datetime
from typing import List, Optional
from uuid import uuid4

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from .models import InvoiceCreate, InvoiceInDB

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "invoice_ai")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "invoices")

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=1000)
db = client[MONGO_DB_NAME]
collection: Collection = db[MONGO_COLLECTION]
LOCAL_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "invoices.json"


def _to_invoice(document: dict) -> InvoiceInDB:
    date_value = document.get("date")
    if isinstance(date_value, str):
        date_value = datetime.fromisoformat(date_value).date()
    elif isinstance(date_value, datetime):
        date_value = date_value.date()

    created_at_value = document.get("created_at")
    if isinstance(created_at_value, str):
        created_at_value = datetime.fromisoformat(created_at_value)

    return InvoiceInDB(
        id=str(document.get("_id") or document.get("id")),
        vendor_name=document["vendor_name"],
        amount=float(document["amount"]),
        date=date_value,
        raw_text=document.get("raw_text", ""),
        source_filename=document.get("source_filename"),
        created_at=created_at_value,
    )


def _read_local_docs() -> List[dict]:
    if not LOCAL_DB_PATH.exists():
        return []
    content = LOCAL_DB_PATH.read_text(encoding="utf-8").strip()
    if not content:
        return []
    return json.loads(content)


def _write_local_docs(rows: List[dict]) -> None:
    LOCAL_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOCAL_DB_PATH.write_text(json.dumps(rows, indent=2), encoding="utf-8")


def _to_mongo_date(invoice_date):
    return datetime.combine(invoice_date, datetime.min.time())


def _insert_local(invoice: InvoiceCreate) -> InvoiceInDB:
    rows = _read_local_docs()
    now = datetime.utcnow()
    payload = {
        "id": str(uuid4()),
        "vendor_name": invoice.vendor_name,
        "amount": float(invoice.amount),
        "date": invoice.date.isoformat(),
        "raw_text": invoice.raw_text,
        "source_filename": invoice.source_filename,
        "created_at": now.isoformat(),
    }
    rows.append(payload)
    _write_local_docs(rows)
    return _to_invoice(payload)


def _list_local(limit: int = 20) -> List[InvoiceInDB]:
    rows = _read_local_docs()
    rows = sorted(rows, key=lambda item: item.get("created_at", ""), reverse=True)
    return [_to_invoice(row) for row in rows[:limit]]


def _find_duplicate_local(vendor_name: str, amount: float, invoice_date) -> Optional[InvoiceInDB]:
    rows = _read_local_docs()
    date_str = invoice_date.isoformat()
    for row in rows:
        if (
            row.get("vendor_name") == vendor_name
            and float(row.get("amount", 0)) == float(amount)
            and row.get("date") == date_str
        ):
            return _to_invoice(row)
    return None


def insert_invoice(invoice: InvoiceCreate) -> InvoiceInDB:
    payload = invoice.model_dump()
    payload["date"] = _to_mongo_date(invoice.date)
    payload["created_at"] = datetime.utcnow()
    try:
        result = collection.insert_one(payload)
        payload["_id"] = result.inserted_id
        return _to_invoice(payload)
    except Exception:
        return _insert_local(invoice)


def list_invoices(limit: int = 20) -> List[InvoiceInDB]:
    try:
        rows = collection.find().sort("created_at", -1).limit(limit)
        return [_to_invoice(row) for row in rows]
    except Exception:
        return _list_local(limit)


def find_duplicate(
    vendor_name: str,
    amount: float,
    invoice_date,
) -> Optional[InvoiceInDB]:
    try:
        row = collection.find_one(
            {
                "vendor_name": vendor_name,
                "amount": amount,
                "date": _to_mongo_date(invoice_date),
            }
        )
        return _to_invoice(row) if row else None
    except Exception:
        return _find_duplicate_local(vendor_name, amount, invoice_date)
