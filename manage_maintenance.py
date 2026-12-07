"""
Alzor Couture — Local Developer Maintenance & Recovery CLI
----------------------------------------------------------
Single-command tool to safely activate maintenance mode or restore normal
storefront operation without touching customer orders, payment records, or
database tables.

Usage:
    python manage_maintenance.py activate [--reason "..."] [--eta "..."] [--admin-password "..."]
    python manage_maintenance.py restore  [--reason "..."] [--admin-password "..."]
    python manage_maintenance.py status
"""

import argparse
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import (
    ADMIN_PASSWORD,
    get_maintenance_logs,
    get_maintenance_state,
    set_maintenance_state,
)


def _verify_authorization(provided_password):
    """Verify administrator authorization before modifying maintenance state."""
    if provided_password is not None:
        if provided_password.strip() != ADMIN_PASSWORD:
            print("[ERROR] Unauthorized: invalid administrator passcode.", file=sys.stderr)
            return False
        return True

    # When invoked locally without --admin-password, verify local environment configuration
    if not ADMIN_PASSWORD:
        print("[ERROR] Unauthorized: ADMIN_PASSWORD is not configured.", file=sys.stderr)
        return False
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Alzor Couture Maintenance & Recovery CLI"
    )
    parser.add_argument(
        "command",
        choices=["activate", "on", "restore", "off", "status"],
        help="Action to perform: activate (on), restore (off), or status"
    )
    parser.add_argument(
        "--reason",
        default="",
        help="Optional public maintenance message / audit reason"
    )
    parser.add_argument(
        "--eta",
        default="",
        help="Optional estimated return time shown to visitors (e.g. '30 minutes')"
    )
    parser.add_argument(
        "--admin-password",
        default=None,
        help="Optional administrator passcode verification"
    )

    args = parser.parse_args()
    cmd = args.command.lower()

    if cmd == "status":
        state = get_maintenance_state()
        print(f"Maintenance Mode : {'ACTIVE' if state['enabled'] else 'DISABLED (NORMAL OPERATION)'}")
        print(f"Control Source   : {state['source']}")
        if state.get("eta"):
            print(f"Estimated Return : {state['eta']}")
        logs = get_maintenance_logs(limit=5)
        if logs:
            print("\nRecent Maintenance Audit Log:")
            for entry in logs:
                print(f"  [{entry['created_at']}] {entry['action']} by {entry['actor']} — {entry['reason']}")
        return 0

    if not _verify_authorization(args.admin_password):
        return 1

    if cmd in ("activate", "on"):
        state = set_maintenance_state(
            enabled=True,
            actor="local_cli",
            reason=args.reason,
            eta=args.eta,
            write_flag_file=True
        )
        print("[OK] Maintenance mode ACTIVATED.")
        print(f"     Source : {state['source']}")
        print("     Public storefront now returns HTTP 503 with the maintenance page.")
        print("     /admin, /healthz, /api/razorpay-webhook, and all DB records remain intact.")
        return 0

    if cmd in ("restore", "off"):
        state = set_maintenance_state(
            enabled=False,
            actor="local_cli",
            reason=args.reason or "Restored normal operation via local CLI",
            eta="",
            write_flag_file=False
        )
        if state.get("enabled") and state.get("source") == "env":
            print("[WARNING] Database and flag file restored, but MAINTENANCE_MODE=true is still set in environment variables.")
            print("          Set MAINTENANCE_MODE=false in .env / Vercel and redeploy to complete restoration.")
            return 2
        print("[OK] Normal storefront operation RESTORED.")
        print(f"     Maintenance Mode : {'ACTIVE' if state['enabled'] else 'DISABLED'}")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
