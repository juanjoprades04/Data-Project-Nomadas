"""Contraseñas y códigos del login (invitaciones y sesiones).

- Las contraseñas se guardan cifradas con argon2: aunque alguien leyera la tabla,
  no podría sacar la contraseña original.
- Los códigos (el del enlace de activación y el de la cookie de sesión) son aleatorios.
  En la base de datos solo se guarda su resumen SHA-256: con la tabla no se puede
  entrar ni activar una cuenta. Basta SHA-256 (y no argon2) porque el código es
  aleatorio y largo, no una palabra que se pueda adivinar.
"""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()

# Si el email no existe se compara contra este hash igualmente, para que la respuesta
# tarde lo mismo y no delate qué emails tienen cuenta.
_HASH_FICTICIO = _hasher.hash("ninguna contraseña coincide con esta")


def cifrar(password: str) -> str:
    return _hasher.hash(password)


def comprobar(password_hash: str | None, password: str) -> bool:
    """True si la contraseña es la correcta. Con hash None (sin cuenta) siempre False."""
    try:
        return _hasher.verify(password_hash or _HASH_FICTICIO, password) and bool(password_hash)
    except (VerificationError, InvalidHashError):
        return False


def nuevo_codigo() -> str:
    """Código aleatorio para un enlace de activación o una cookie (43 caracteres)."""
    return secrets.token_urlsafe(32)


def resumen(codigo: str) -> str:
    """Lo que se guarda en la base de datos en lugar del código."""
    return hashlib.sha256(codigo.encode()).hexdigest()
