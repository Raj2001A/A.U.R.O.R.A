# User authentication manager
# Lazy initialization to avoid bcrypt import-time errors

_DEFAULT_ADMIN_HASH = None

def _get_admin_hash():
    global _DEFAULT_ADMIN_HASH
    if _DEFAULT_ADMIN_HASH is None:
        from auth.security import get_password_hash
        _DEFAULT_ADMIN_HASH = get_password_hash("admin123")
    return _DEFAULT_ADMIN_HASH

async def authenticate_user(username: str, password: str):
    from auth.security import verify_password
    if username == "admin" and verify_password(password, _get_admin_hash()):
        return {"username": "admin", "role": "owner", "id": 1}
    return None
