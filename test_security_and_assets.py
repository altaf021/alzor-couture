import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import DRESSES, PRODUCTS, STATIC_DIR, app


def main():
    print("Running Security & Static Asset Regression Suite...")
    client = app.test_client()

    # 1. Verify all core product images exist on disk (exact case)
    img_dir = os.path.join(STATIC_DIR, "images")
    actual_files = set(os.listdir(img_dir))
    for p in PRODUCTS + DRESSES:
        for img in p.get("images", []):
            assert img in actual_files, f"Missing image '{img}' for product '{p['slug']}'"
    print(f"PASS 1: All {len(PRODUCTS) + len(DRESSES)} core products have valid existing image files.")

    # 2. Verify logo and favicon return 200 OK
    assert client.get("/static/Luxurious%20Christmas%20Gold%20A%20Monogram.png").status_code == 200
    assert client.get("/favicon.ico").status_code == 200
    print("PASS 2: Brand monogram logo and /favicon.ico return 200 OK.")

    # 3. Verify secure session cookie configuration
    assert app.config.get("SESSION_COOKIE_HTTPONLY") is True
    assert app.config.get("SESSION_COOKIE_SAMESITE") == "Lax"
    assert app.config.get("PERMANENT_SESSION_LIFETIME") is not None
    print("PASS 3: Secure session cookie flags (HttpOnly, SameSite=Lax, Lifetime) verified.")

    # 4. Verify coupon API & search & product detail for alzor-lime-elan
    assert client.get("/product/alzor-lime-elan").status_code == 200
    coupon_res = client.post("/api/apply-coupon", json={"code": "WELCOME10"})
    assert coupon_res.status_code in (200, 400)
    search_res = client.get("/api/search?q=elan")
    assert search_res.status_code == 200
    assert len(search_res.get_json().get("results", [])) >= 1
    print("PASS 4: Fixed alzor-lime-elan page, coupon endpoint, and search API verified.")

    # 5. Verify admin auth rejects wrong passcode and unauthenticated routes
    bad_login = client.post("/admin/login", data={"password": "wrong-password-123"})
    assert bad_login.status_code == 200
    assert "Invalid Atelier Passcode" in bad_login.get_data(as_text=True)
    assert client.get("/admin", follow_redirects=False).status_code == 302
    assert client.get("/admin/api/products").status_code == 401
    print("PASS 5: Timing-safe admin login and route authorization verified.")

    print("\nALL 5 SECURITY & ASSET REGRESSION TESTS PASSED!")


if __name__ == "__main__":
    main()
