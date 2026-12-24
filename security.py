import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt
import bcrypt
import config

# JWT configuration is now loaded from config.py (which reads from environment variables)
SECRET_KEY = config.SECRET_KEY
ALGORITHM = config.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = config.ACCESS_TOKEN_EXPIRE_MINUTES

# 1. Función para encriptar la contraseña
def obtener_password_hasheado(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(pwd_bytes, salt)
    return hashed_password.decode('utf-8')

# 2. Función para verificar si la contraseña coincide
def verificar_password(password_plano: str, password_hasheado: str) -> bool:
    password_plano_bytes = password_plano.encode('utf-8')
    if len(password_plano_bytes) > 72:
        return False
    password_hasheado_bytes = password_hasheado.encode('utf-8')
    return bcrypt.checkpw(password_plano_bytes, password_hasheado_bytes)

# 3. Función para generar el Token JWT
def crear_token_acceso(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# 4. Recovery codes: 80 random bits, shown once and stored only as a hash.
RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # No I, O, 0 or 1.

def crear_codigo_recuperacion() -> str:
    raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(16))
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))

def hash_codigo_recuperacion(codigo: str) -> str:
    normalizado = "".join(char for char in codigo.upper() if char.isalnum())
    return hashlib.sha256(normalizado.encode("utf-8")).hexdigest()
