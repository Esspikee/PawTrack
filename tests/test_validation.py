import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from pydantic import ValidationError
from schemas import CapturaCreate, UsuarioCreate
from security import obtener_password_hasheado, verificar_password


class InputValidationTest(unittest.TestCase):
    def test_login_rejects_oversized_passwords_without_crashing(self):
        hashed = obtener_password_hasheado("correct-password")
        self.assertTrue(verificar_password("correct-password", hashed))
        self.assertFalse(verificar_password("wrong-password", hashed))
        self.assertFalse(verificar_password("x" * 73, hashed))
        self.assertFalse(verificar_password("🐾" * 19, hashed))

    def test_catch_rejects_invalid_places_and_database_overflows(self):
        valid = dict(foto_url="/uploads/a.jpg", latitud=0, longitud=0, precision_m=10)
        self.assertEqual(CapturaCreate(**valid).latitud, 0)  # Zero is a real coordinate.
        for overrides in (
            {"latitud": 91}, {"latitud": -91}, {"longitud": -181}, {"latitud": float("inf")},
            {"precision_m": -1}, {"precision_m": float("nan")}, {"especie": "Loro"},
            {"nombre": "x" * 81}, {"color_principal": "x" * 51}, {"descripcion": "x" * 256},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValidationError):
                CapturaCreate(**(valid | overrides))

    def test_registration_rejects_invalid_username(self):
        for name in ("", "   ", "x" * 51):
            with self.subTest(name=name), self.assertRaises(ValidationError):
                UsuarioCreate(username=name, email="tester@example.com", password="long-enough")
