import os
import sqlite3
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import ADMIN_PASSWORD, SQLITE_DB_PATH, STATIC_DIR, app, find_product


def main():
    print("Running Product Image Visibility Regression Suite...")
    client = app.test_client()
    slug = "scarlet-muse-set-black"
    target_hide = "SMB-2.png"

    # 1. Unauthorized requests must be rejected
    assert client.get(f"/admin/api/products/{slug}/images/visibility").status_code == 401
    assert client.post(f"/admin/api/products/{slug}/images/visibility/preview", json={}).status_code == 401
    assert client.post(f"/admin/api/products/{slug}/images/visibility/apply", json={}).status_code == 401
    assert client.post(f"/admin/api/products/{slug}/images/visibility/restore", json={}).status_code == 401
    print("PASS 1: Unauthenticated image visibility endpoints strictly return 401.")

    # 2. Admin login & initial state check
    login_res = client.post("/admin/login", data={"password": ADMIN_PASSWORD}, follow_redirects=True)
    assert login_res.status_code == 200
    assert "openImageVisibilityModal" in login_res.get_data(as_text=True)

    vis_res = client.get(f"/admin/api/products/{slug}/images/visibility")
    assert vis_res.status_code == 200
    vis_data = vis_res.get_json()
    assert target_hide in vis_data["all_images"]
    assert vis_data["hidden_images"] == []
    print("PASS 2: Authenticated admin can inspect all product images.")

    # 3. Preview does NOT mutate storefront or database
    prev_res = client.post(
        f"/admin/api/products/{slug}/images/visibility/preview",
        json={"hidden_images": [target_hide]}
    )
    assert prev_res.status_code == 200
    prev_data = prev_res.get_json()
    assert target_hide not in prev_data["visible_images"]
    assert target_hide in find_product(slug)["images"]

    # Previewing hiding ALL images triggers safe 1-image fallback
    prev_all = client.post(
        f"/admin/api/products/{slug}/images/visibility/preview",
        json={"hidden_images": vis_data["all_images"]}
    )
    assert prev_all.status_code == 200
    assert prev_all.get_json()["fallback_applied"] is True
    assert len(prev_all.get_json()["visible_images"]) == 1
    print("PASS 3: Preview mode works accurately with non-empty gallery fallback and zero DB side effects.")

    # 4. Apply visibility change -> storefront hides SMB-2.png, original file & admin view intact
    apply_res = client.post(
        f"/admin/api/products/{slug}/images/visibility/apply",
        json={"hidden_images": [target_hide], "reason": "Regression test hide"}
    )
    assert apply_res.status_code == 200
    assert target_hide in apply_res.get_json()["hidden_images"]
    assert os.path.isfile(os.path.join(STATIC_DIR, "images", target_hide))

    pub_html = client.get(f"/product/{slug}").get_data(as_text=True)
    assert target_hide not in pub_html
    assert "SMB.png" in pub_html
    assert target_hide in find_product(slug, include_inactive=True)["all_images"]

    # Verify cart still works cleanly
    cart_res = client.post("/add-to-cart", data={"slug": slug, "size": "M", "quantity": 1})
    assert cart_res.status_code in (200, 302)
    print("PASS 4: Hidden image omitted on storefront while original file, admin view, and cart remain intact.")

    # 5. Restore all images -> storefront displays SMB-2.png again + audit logs recorded
    rest_res = client.post(
        f"/admin/api/products/{slug}/images/visibility/restore",
        json={"reason": "Regression test restore"}
    )
    assert rest_res.status_code == 200
    rest_data = rest_res.get_json()
    assert rest_data["hidden_images"] == []
    actions = [l["action"] for l in rest_data["logs"]]
    assert "HIDE" in actions and "RESTORE_ALL" in actions
    assert target_hide in client.get(f"/product/{slug}").get_data(as_text=True)
    print("PASS 5: Restore all images verified and audit log recorded (HIDE + RESTORE_ALL).")

    # Cleanup test DB entries
    if os.path.isfile(SQLITE_DB_PATH):
        conn = sqlite3.connect(SQLITE_DB_PATH)
        conn.execute("DELETE FROM alzor_image_visibility WHERE product_slug = ?", (slug,))
        conn.execute("DELETE FROM alzor_image_visibility_log WHERE product_slug = ?", (slug,))
        conn.commit()
        conn.close()

    print("\nALL 5 PRODUCT IMAGE VISIBILITY TESTS PASSED!")


if __name__ == "__main__":
    main()
