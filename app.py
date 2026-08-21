"""Portfolio-safe inventory and sales-order report automation API.

Flask service for retrieving CSV reports from multiple Emiza warehouse contexts.
Operational credentials are read from environment variables and are not stored
in this public repository.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

import requests
from flask import Flask, Response, jsonify, request

app = Flask(__name__)

LOGIN_URL = os.getenv(
    "EMIZA_LOGIN_URL",
    "https://edge-service.emizainc.com/identity-service/user/login",
)
INVENTORY_BASE_URL = os.getenv(
    "EMIZA_INVENTORY_URL",
    "https://edge-service.emizainc.com/inventory-service/api/v1/inventory/report/seller/csv",
)
SALES_BASE_URL = os.getenv(
    "EMIZA_SALES_ORDER_URL",
    "https://edge-service.emizainc.com/warehouse-order-processing-service/api/v1/warehouse/order/report/csv",
)
TENANT_ID = os.getenv("EMIZA_TENANT_ID", "1")
USER_ID = os.getenv("EMIZA_USER_ID", "")
DEVICE_ID = os.getenv("EMIZA_DEVICE_ID", "armaze-web")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "45"))


def env_account(prefix: str):
    return {
        "cred": os.getenv(f"{prefix}_CRED", ""),
        "password": os.getenv(f"{prefix}_PASSWORD", ""),
        "seller_id": os.getenv(f"{prefix}_SELLER_ID", ""),
        "warehouse_id": os.getenv(f"{prefix}_WAREHOUSE_ID", ""),
    }


ACCOUNTS = {
    "RATAN": env_account("RATAN"),
    "ACT B2B": env_account("ACT_B2B"),
    "RETAIL": env_account("RETAIL"),
    "MUMBAI": env_account("MUMBAI"),
    "Nelamangala": env_account("NELAMANGALA"),
}


def get_account(name: str):
    account = ACCOUNTS.get(name)
    if not account:
        return None, "Invalid warehouse"
    missing = [k for k, v in account.items() if not v]
    if missing:
        return None, f"Warehouse configuration is incomplete: {', '.join(missing)}"
    return account, None


def login(account):
    response = requests.post(
        LOGIN_URL,
        json={
            "cred": account["cred"],
            "password": account["password"],
            "user_type": "SELLERS",
            "is_otp_login": False,
        },
        headers={"content-type": "application/json", "x-device-id": DEVICE_ID},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    pim_sid = response.headers.get("pim-sid")
    if not pim_sid:
        raise RuntimeError("Downstream login did not return a pim-sid session header")
    return pim_sid


def report_headers(account, pim_sid, include_user=True):
    headers = {
        "pim-sid": pim_sid,
        "x-device-id": DEVICE_ID,
        "x-seller-id": account["seller_id"],
        "x-tenant-id": TENANT_ID,
        "x-warehouse-id": account["warehouse_id"],
    }
    if include_user and USER_ID:
        headers["x-user-id"] = USER_ID
    return headers


def csv_response(text: str, filename: str, status_code: int = 200):
    return Response(
        text,
        status=status_code,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.get("/")
def home():
    return jsonify(
        {
            "service": "inventory-automation",
            "status": "running",
            "warehouses": list(ACCOUNTS.keys()),
        }
    )


@app.get("/get-inventory")
def get_inventory():
    try:
        warehouse = request.args.get("warehouse", "")
        account, error = get_account(warehouse)
        if error:
            return jsonify({"status": "FAILED", "message": error}), 400

        pim_sid = login(account)
        params = {
            "report_type": "inventory_report",
            "filter": "created_at",
            "seller_id": account["seller_id"],
            "warehouseId": account["warehouse_id"],
        }
        response = requests.get(
            INVENTORY_BASE_URL,
            params=params,
            headers=report_headers(account, pim_sid),
            timeout=REQUEST_TIMEOUT,
        )
        if not response.ok:
            return jsonify({"status": "FAILED", "message": "Inventory report request failed"}), response.status_code
        return csv_response(response.text, f"inventory_{warehouse.replace(' ', '_')}.csv")

    except requests.RequestException as exc:
        return jsonify({"status": "ERROR", "message": f"Downstream request failed: {exc}"}), 502
    except Exception as exc:
        return jsonify({"status": "ERROR", "message": str(exc)}), 500


@app.get("/get-sales-orders")
def get_sales_orders():
    try:
        warehouse = request.args.get("warehouse", "")
        try:
            days = max(1, min(int(request.args.get("days", 3)), 90))
        except ValueError:
            return jsonify({"status": "FAILED", "message": "days must be an integer"}), 400

        account, error = get_account(warehouse)
        if error:
            return jsonify({"status": "FAILED", "message": error}), 400

        pim_sid = login(account)
        today = datetime.today()
        from_date = (today - timedelta(days=days)).strftime("%Y-%m-%d")
        to_date = today.strftime("%Y-%m-%d")

        params = {
            "seller_id": account["seller_id"],
            "generated_by": "Automation",
            "userName": "Automation",
            "from": from_date,
            "to": to_date,
            "reportType": "sale_order_report",
            "filter": "created_at",
            "warehouseId": account["warehouse_id"],
            "version": "v1",
        }
        response = requests.get(
            SALES_BASE_URL,
            params=params,
            headers=report_headers(account, pim_sid, include_user=False),
            timeout=REQUEST_TIMEOUT,
        )
        if not response.ok:
            return jsonify({"status": "FAILED", "message": "Sales-order report request failed"}), response.status_code
        return csv_response(
            response.text,
            f"sales_orders_{warehouse.replace(' ', '_')}_{from_date}_to_{to_date}.csv",
        )

    except requests.RequestException as exc:
        return jsonify({"status": "ERROR", "message": f"Downstream request failed: {exc}"}), 502
    except Exception as exc:
        return jsonify({"status": "ERROR", "message": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
