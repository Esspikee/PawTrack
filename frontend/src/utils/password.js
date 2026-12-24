// Mirrors the server rule: at least 8 characters and at most 72 bytes (bcrypt).
export function passwordProblem(password, confirmation) {
  if (password !== confirmation) return "Las contraseñas no coinciden.";
  if (password.length < 8) return "La contraseña debe tener al menos 8 caracteres.";
  if (new TextEncoder().encode(password).length > 72) return "La contraseña es demasiado larga.";
  return "";
}
