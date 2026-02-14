# Domain Database

A powerful web application for searching expired domains, checking Google index status, and verifying registration availability.

## Quick Start

### 1. Install Dependencies
```bash
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your API keys and password
```

### 3. Run
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4. Access
Open http://localhost:8000 and enter your dashboard password.

## Features
- Domain Search with advanced filters
- Google Index verification (Serper.dev)
- Availability check (Namecheap API)
- Bulk CSV import/export
- Password protected dashboard

## Documentation
See [OVERVIEW.md](OVERVIEW.md) for detailed documentation.
