from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.models.user import User
from app.services.auth import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_verifies_only_matching_password():
    stored = hash_password("correct-horse-battery-staple")
    assert stored.startswith("scrypt$")
    assert verify_password("correct-horse-battery-staple", stored)
    assert not verify_password("not-the-password", stored)


def test_access_token_is_signed_and_contains_user_id():
    user_id = uuid4()
    token = create_access_token(User(id=user_id, email="reader@example.com", is_admin=False))
    assert decode_access_token(token) == user_id
    with pytest.raises(HTTPException):
        decode_access_token(f"{token[:-1]}x")
