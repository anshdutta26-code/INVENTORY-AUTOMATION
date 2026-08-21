# Inventory & Sales Order Automation API

Multi-warehouse Flask service for downloading inventory and sales-order reports from Emiza and exposing them through simple HTTP endpoints.

## Architecture

```text
Planning / Reporting Tool
        ↓
Flask API
        ↓
Warehouse Selection
        ↓
Emiza Authentication
        ↓
Inventory Report API
        ↓
CSV Inventory Download

or

Planning / Reporting Tool
        ↓
Flask API
        ↓
Warehouse Selection + Date Window
        ↓
Emiza Authentication
        ↓
Sales Order Report API
        ↓
CSV Sales Order Download
```

## Process & Logic

### Inventory flow

1. A caller requests `/get-inventory?warehouse=<name>`.
2. The API resolves the correct warehouse/account context.
3. It authenticates with Emiza and obtains the downstream session identifier.
4. Seller ID and warehouse ID are applied to the inventory-report request.
5. The returned CSV is streamed back to the caller as a downloadable file.

### Sales-order flow

1. A caller requests `/get-sales-orders?warehouse=<name>&days=3`.
2. The API resolves the warehouse context and validates the requested date window.
3. It calculates the `from` and `to` dates. The default is the previous three days.
4. The service authenticates with Emiza.
5. A sales-order CSV report is requested for that warehouse and date range.
6. The resulting CSV is streamed back to the caller.

## Warehouse Architecture

The public portfolio implementation keeps the same multi-context design for:

- RATAN
- ACT B2B
- RETAIL
- MUMBAI
- Nelamangala

Credentials and operational IDs are supplied through environment variables rather than hard-coded in the repository.

## Technology Stack

- Python
- Flask
- Requests
- CSV report APIs
- Gunicorn
- Environment-variable based configuration

## API Endpoints

### Health

```http
GET /
```

### Inventory report

```http
GET /get-inventory?warehouse=RETAIL
```

### Sales-order report

```http
GET /get-sales-orders?warehouse=RETAIL&days=3
```

The `days` value is constrained to a practical range in this public implementation.

## Configuration

Use `.env.example` as the configuration reference. Real login credentials, seller IDs and warehouse IDs are deliberately excluded from this public portfolio repository.

## Security

This repository is a sanitized public version of the working architecture. Any credentials that existed in an operational version should be treated as sensitive, rotated if necessary, and stored only through deployment secrets or a managed secret store.

## Run locally

```bash
pip install -r requirements.txt
# configure environment variables based on .env.example
python app.py
```

## Why this project matters

The API provides a reusable integration layer for inventory planning and order reporting. Instead of manually signing into separate warehouse contexts and downloading reports one by one, an upstream tool can request the required warehouse dataset through a consistent endpoint and use the returned CSV in planning, reconciliation or automation workflows.
