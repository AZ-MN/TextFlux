# TextFlux - Universal Text Format Converter

TextFlux is a web-based tool for converting between various text and document formats including MD, HTML, CSV, DOCX, XLSX, PDF, and more.

## Project Structure

- `backend/`: Python FastAPI application handling the conversion logic.
- `frontend/`: Next.js React application for the user interface.

## Prerequisites

- Python 3.8+
- Node.js 16+
- npm or yarn

## Setup & Run

### 1. Backend (Python)

Navigate to the `backend` directory:

```bash
cd backend
```

Create a virtual environment (optional but recommended):

```bash
python -m venv venv
# Windows
.\venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the server:

```bash
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.

### 2. Frontend (Next.js)

Open a new terminal and navigate to the `frontend` directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Run the development server:

```bash
npm run dev
```

The application will be available at `http://localhost:3000`.

## Supported Conversions

- **Tabular**: CSV <-> XLSX <-> XLS <-> HTML Table <-> Markdown Table
- **Document**: MD <-> HTML <-> TXT <-> DOCX
- **Export Only**: PDF (from text/html sources)

## Notes

- PDF generation uses `fpdf` for basic text/html conversion. For complex layouts, additional system dependencies might be required.
- DOCX conversion is handled via `python-docx`.
