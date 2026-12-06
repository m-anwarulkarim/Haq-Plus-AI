"""CLI helper to generate VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY for .env."""

from app.services.web_push import generate_vapid_keypair

if __name__ == "__main__":
    pub, priv = generate_vapid_keypair()
    print(f"VAPID_PUBLIC_KEY={pub}")
    print(f"VAPID_PRIVATE_KEY={priv}")
    print("VAPID_SUBJECT=mailto:support@haqplus.com")
