# AI Invoice Processing System (Simple MVP)

A simple end-to-end invoice processing app using:
- **FastAPI** backend
- **OCR** with Tesseract (and optional LLM extraction)
- **LLM** via OpenAI or Ollama
- **MongoDB** storage
- **Streamlit** frontend

## 1) Project Structure

- `backend/` - API + OCR + LLM + MongoDB logic
- `frontend/` - Streamlit UI
- `docker-compose.yml` - local MongoDB container
- `.env.example` - environment config template

## 2) Prerequisites

- Python 3.10+
- Tesseract OCR installed on your machine
- Docker (optional, for MongoDB)
- OpenAI API key OR Ollama running locally

## 3) Setup

### A. MongoDB

Use Docker (recommended):

```bash
docker compose up -d
```

### B. Environment Variables

Copy and edit:

```bash
copy .env.example .env
```

Set:
- `LLM_PROVIDER=openai` with `OPENAI_API_KEY=...`
  - or
- `LLM_PROVIDER=ollama` with local Ollama running

If Tesseract is not in PATH, set `TESSERACT_CMD` in `.env`.

### C. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### D. Frontend

Open another terminal:

```bash
cd frontend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py --server.port 8501
```

## 4) Use the App

1. Open Streamlit UI at `http://localhost:8501`
2. Upload an invoice image (`png/jpg/jpeg`)
3. Click **Process Invoice**
4. View extracted fields:
   - vendor name
   - amount
   - date
5. Click **Refresh Invoices** to view saved records

## 5) API Endpoints

- `GET /health`
- `GET /invoices?limit=20`
- `POST /extract` (multipart image file)

## Notes

- This is intentionally minimal and simple.
- Current upload supports image invoices only (not PDF) for MVP simplicity.
- If LLM is unavailable, extraction falls back to a basic regex parser.
