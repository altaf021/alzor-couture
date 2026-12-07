# Alzor Couture — Maintenance & Recovery Guide

This system provides a **reversible, administrator-controlled maintenance mode** for Alzor Couture.
- **Disabled by default:** Normal storefront operation runs unless maintenance mode is explicitly activated.
- **Data-safe:** Customer records, orders, inventory, uploaded images, and Razorpay payment records are never modified or deleted.
- **Payment-safe:** `/api/razorpay-webhook` stays active during maintenance so any in-flight Razorpay payment is still verified and recorded. Payment signature verification is never disabled.

---

## 1. Single Local Commands (CLI)

Run these commands from `C:\Users\alibo\Desktop\azhar\alzor-couture`:

### Activate Maintenance Mode
```powershell
python manage_maintenance.py activate
```
Optional custom message and estimated return time:
```powershell
python manage_maintenance.py activate --reason "Scheduled catalog and atelier update." --eta "Today at 6:00 PM IST"
```

### Restore Normal Operation
```powershell
python manage_maintenance.py restore
```

### Check Current Status & Audit Log
```powershell
python manage_maintenance.py status
```

*(Note: `on` and `off` are also accepted aliases for `activate` and `restore`.)*

---

## 2. Admin Dashboard Controls (Web UI)

1. Sign in to `/admin` using your administrator passcode (`ADMIN_PASSWORD`).
2. In the top header bar, click **`🛠 Maintenance: OFF`** to activate maintenance mode, or **`🛠 MAINTENANCE ACTIVE — RESTORE SITE`** to restore normal operation.
3. Unauthenticated users receive `401 Unauthorized` on all maintenance endpoints (`/admin/api/maintenance/*`).

---

## 3. Production / Vercel Override (Environment Variable)

If you want to activate or restore maintenance mode directly from the Vercel Dashboard without running local commands:

1. Open **Vercel → alzor-couture → Settings → Environment Variables**.
2. Set `MAINTENANCE_MODE` to `true` (to activate) or `false` (to restore).
3. Optional: set `MAINTENANCE_MESSAGE` and `MAINTENANCE_ETA`.
4. Redeploy the latest deployment from **Deployments**.

> **Precedence order:** `MAINTENANCE_MODE` env var → local `maintenance.flag` → database `alzor_site_settings`.

---

## 4. Audit Logging

Every activation and restoration is recorded in two places:
- **Database table:** `alzor_maintenance_log` (stores `action`, `actor`, `reason`, `eta`, and `created_at`).
- **Local log file:** `maintenance.log` (gitignored).

---

## 5. Pre-Modification Backup & Rollback

A full pre-modification backup was saved outside the repository at:
- `C:\Users\alibo\Desktop\azhar\backups\alzor-couture-pre-maintenance-20261207.zip`
- Git branch: `backup/pre-maintenance`
