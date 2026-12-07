import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import ADMIN_PASSWORD, app, get_maintenance_logs, get_maintenance_state


def run_cli(*args):
    return subprocess.run(
        [sys.executable, os.path.join(BASE_DIR, "manage_maintenance.py"), *args],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        check=False,
    )


def main():
    print("Running Maintenance & Recovery System Verification...")
    client = app.test_client()

    # 1. Disabled by default
    state0 = get_maintenance_state()
    assert state0["enabled"] is False, f"Expected disabled by default, got {state0}"
    r_home = client.get("/")
    assert r_home.status_code == 200
    print("PASS 1: Maintenance mode is disabled by default; storefront returns 200 OK.")

    # 2. Unauthorized access blocked
    assert client.get("/admin/api/maintenance/status").status_code == 401
    assert client.post("/admin/api/maintenance/activate").status_code == 401
    assert client.post("/admin/api/maintenance/restore").status_code == 401
    bad_cli = run_cli("activate", "--admin-password", "wrong-passcode")
    assert bad_cli.returncode != 0
    print("PASS 2: Unauthenticated maintenance endpoints and bad CLI password rejected.")

    # 3. Single local command to ACTIVATE maintenance mode
    res_on = run_cli("activate", "--reason", "Scheduled atelier update.", "--eta", "30 minutes")
    assert res_on.returncode == 0, res_on.stderr
    assert os.path.isfile(os.path.join(BASE_DIR, "maintenance.flag"))

    # Storefront returns 503 + maintenance page
    r_maint = client.get("/")
    assert r_maint.status_code == 503
    body = r_maint.get_data(as_text=True)
    assert "Scheduled atelier update." in body
    assert "30 minutes" in body
    assert r_maint.headers.get("Retry-After") == "3600"

    # API routes return 503 JSON (except webhook)
    r_api = client.post("/create-razorpay-order", json={})
    assert r_api.status_code == 503
    assert r_api.get_json().get("maintenance") is True

    # Static, healthz, admin, and Razorpay webhook stay operational
    assert client.get("/static/Luxurious%20Christmas%20Gold%20A%20Monogram.png").status_code == 200
    r_hz = client.get("/healthz")
    assert r_hz.status_code == 200
    assert r_hz.get_json()["maintenance_mode"] is True
    assert client.get("/admin/login").status_code == 200

    r_wh = client.post("/api/razorpay-webhook", data=b"{}", content_type="application/json")
    assert r_wh.status_code != 503 or not (r_wh.get_json() or {}).get("maintenance")
    print("PASS 3: CLI activation verified (503 maintenance page, static/admin/healthz/webhook preserved).")

    # 4. Single local command to RESTORE normal operation
    res_off = run_cli("restore")
    assert res_off.returncode == 0, res_off.stderr
    assert not os.path.isfile(os.path.join(BASE_DIR, "maintenance.flag"))

    r_restored = client.get("/")
    assert r_restored.status_code == 200
    r_hz2 = client.get("/healthz")
    assert r_hz2.status_code == 200
    assert r_hz2.get_json()["maintenance_mode"] is False
    print("PASS 4: CLI restore verified; storefront immediately back to 200 OK.")

    # 5. Authenticated Admin API toggle & restore
    login_res = client.post("/admin/login", data={"password": ADMIN_PASSWORD}, follow_redirects=True)
    assert login_res.status_code == 200
    assert "Maintenance: OFF" in login_res.get_data(as_text=True)

    api_on = client.post("/admin/api/maintenance/activate", json={"reason": "Admin UI test", "eta": "10 mins"})
    assert api_on.status_code == 200
    assert client.get("/").status_code == 503

    api_off = client.post("/admin/api/maintenance/restore", json={"reason": "Admin UI restore"})
    assert api_off.status_code == 200
    assert client.get("/").status_code == 200
    print("PASS 5: Authenticated Admin API activate/restore verified.")

    # 6. Audit logs recorded
    logs = get_maintenance_logs(limit=10)
    actions = [l["action"] for l in logs]
    assert "ACTIVATE" in actions and "RESTORE" in actions
    assert os.path.isfile(os.path.join(BASE_DIR, "maintenance.log"))
    print("PASS 6: Audit logs verified in both database (alzor_maintenance_log) and maintenance.log.")

    print("\nALL 6 MAINTENANCE & RECOVERY TESTS PASSED!")


if __name__ == "__main__":
    main()
