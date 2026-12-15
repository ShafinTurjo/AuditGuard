import bcrypt

MAX_BYTES = 72  # bcrypt limit


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8")[:MAX_BYTES], bcrypt.gensalt()).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8")[:MAX_BYTES], hashed_password.encode())
    except ValueError:
        return False


# Used to keep login timing constant for unknown users.
DUMMY_HASH = hash_password("dummy-password-for-timing")
