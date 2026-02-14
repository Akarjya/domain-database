# Domain Database - Project Overview

A comprehensive web application for searching, filtering, and analyzing expired/dropped domains with Google Index verification and availability checking.

---

## Features

### 1. Domain Search & Filter
- **Full-text search** across millions of domains
- **Filter by extension** (.com, .net, .org, etc.)
- **Exclude extensions** (.xyz, .ru, etc.)
- **Date range filtering** (when domain was added)
- **Length filtering** (min/max characters)
- **Character filters** (numbers, hyphens)
- **Clean domains only** (filter out adult/spam words)
- **Bulk CSV import** with date parsing
- **Bulk CSV export**

### 2. Domain Checker (Expired Domain Finder)
- **Step 1: Google Index Check** - Verify if domain is indexed in Google (via Serper.dev API)
- **Step 2: Availability Check** - Check if domain is available for registration (via Namecheap API)
- **Real-time progress tracking**
- **Export results to CSV**
- **Filter by Homepage Indexed / No Homepage**

### 3. Security
- **Password protected dashboard**
- **Session-based authentication**
- **API authentication for all endpoints**

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3.10+, FastAPI |
| Database | SQLite |
| Frontend | HTML, TailwindCSS, JavaScript |
| APIs | Serper.dev (Google Index), Namecheap (Availability) |

---

## Project Structure

```
Domain Database/
├── app/
│   ├── main.py              # FastAPI application & routes
│   ├── database.py          # Database operations
│   ├── checker_routes.py    # Domain checker API routes
│   ├── filters.py           # Word filtering utilities
│   ├── importer.py          # CSV import functionality
│   ├── utils.py             # Helper utilities
│   └── services/
│       ├── serper_service.py    # Google Index API
│       └── namecheap_service.py # Domain availability API
├── templates/
│   ├── index.html           # Main dashboard
│   ├── domain_checker.html  # Domain checker page
│   └── login.html           # Login page
├── static/
│   └── js/
│       ├── app.js               # Main app JavaScript
│       └── domain_checker.js    # Checker functionality
├── data/
│   └── domains.db           # SQLite database
├── wordlists/
│   └── adult_words.txt      # Blocked words list
├── .env                     # Environment variables (API keys)
├── .env.example             # Example environment file
├── requirements.txt         # Python dependencies
└── README.md
```

---

## Environment Variables

Create a `.env` file with the following:

```env
# Dashboard Password (REQUIRED)
DASHBOARD_PASSWORD=your_secret_password_here

# Serper.dev API (Google Index Check)
SERPER_API_KEY=your_serper_api_key

# Namecheap API (Domain Availability Check)
NAMECHEAP_API_USER=your_username
NAMECHEAP_API_KEY=your_api_key
NAMECHEAP_CLIENT_IP=your_server_ip
NAMECHEAP_SANDBOX=false
```

---

## API Endpoints

### Authentication
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/login` | GET/POST | Login page & authentication |
| `/logout` | GET | Logout and clear session |

### Web Pages
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main domain search dashboard |
| `/domain-checker` | GET | Domain checker tool |

### Domain Search API
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/domains` | GET | Search domains with filters |
| `/api/export` | GET | Export filtered domains to CSV |
| `/api/stats` | GET | Database statistics |
| `/api/extensions` | GET | List all extensions |
| `/api/dates` | GET | List available dates |

### Import API
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/import` | POST | Import single CSV |
| `/api/import/bulk` | POST | Import multiple CSVs |

### Domain Checker API
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/checker/start` | POST | Start domain checking job |
| `/api/checker/status/{job_id}` | GET | Get job status |
| `/api/checker/results/{job_id}` | GET | Get job results |

---

## Local Development

### 1. Install Dependencies
```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Linux/Mac)
source venv/bin/activate

# Install packages
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
# Copy example env file
cp .env.example .env

# Edit .env with your values
```

### 3. Run Server
```bash
# Development with auto-reload
uvicorn app.main:app --reload --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4. Access Dashboard
- Open: http://localhost:8000
- Enter your dashboard password

---

## Production Deployment

See deployment instructions for your hosting platform. The app requires:

1. **Python 3.10+** runtime
2. **Persistent storage** for SQLite database
3. **Environment variables** configured
4. **Port 8000** (or configured port) exposed

### Recommended Hosting
- ServerAvatar (VPS)
- DigitalOcean Droplet
- AWS EC2
- Any VPS with Python support

---

## API Keys Setup

### Serper.dev (Google Index Check)
1. Sign up at https://serper.dev
2. Get API key from dashboard
3. Free tier: 2,500 searches/month

### Namecheap (Domain Availability)
1. Login to Namecheap account
2. Go to Profile → Tools → API Access
3. Enable API access (requires $50+ balance OR 20+ domains)
4. Whitelist your server's IP address
5. Generate API key

---

## License

Private project - All rights reserved.
