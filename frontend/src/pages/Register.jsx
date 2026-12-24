import { useTranslation } from "../i18n/useTranslation";
import { useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon";
import PixelButton from "../components/PixelButton";
import RecoveryCode from "../components/RecoveryCode";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { passwordProblem } from "../utils/password";

const initialForm = { username: "", email: "", password: "", confirmPassword: "" };

function Register() {
  const { t } = useTranslation();
  const [form, setForm] = useState(initialForm);
  const [visiblePasswords, setVisiblePasswords] = useState({ password: false, confirmPassword: false });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const { register } = usePawTrack();
  const [recoveryCode, setRecoveryCode] = useState("");

  const updateField = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const togglePassword = (field) => {
    setVisiblePasswords((current) => ({ ...current, [field]: !current[field] }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    const problem = passwordProblem(form.password, form.confirmPassword);
    if (problem) {
      setError(problem);
      return;
    }

    setSubmitting(true);
    try {
      const account = await register({
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
      });
      setRecoveryCode(account.codigo_recuperacion);
    } catch (registerError) {
      if (registerError.status === 409) setError(registerError.message || t("El correo o usuario ya existe."));
      else if (registerError.status === 422) setError(t("Escribe un correo válido y revisa los datos."));
      else setError(registerError.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (recoveryCode) return <main className="auth-screen">
    <TopBar backTo="/login" title={t("Crear cuenta")} />
    <section className="auth-card">
      <p className="form-message success" role="status">{t("Cuenta creada. Ya puedes iniciar sesión.")}</p>
      <RecoveryCode code={recoveryCode} />
      <PixelButton className="full-width" to="/login">{t("Ya lo guardé, iniciar sesión")}</PixelButton>
    </section>
  </main>;

  return (
    <main className="auth-screen">
      <TopBar backTo="/" title={t("Crear cuenta")} />
      <section className="auth-card">
        <form className="auth-form" onSubmit={handleSubmit}>
          {error && <p className="form-message error" role="alert">{t(error)}</p>}

          <label>{t("Usuario")}<span className="input-wrap">
              <input autoComplete="username" name="username" onChange={updateField} placeholder={t("Tu nombre de usuario")} required type="text" value={form.username} />
              <Icon name="user" size={20} />
            </span>
          </label>

          <label>{t("Correo electrónico")}<span className="input-wrap">
              <input autoComplete="email" name="email" onChange={updateField} placeholder={t("ejemplo@correo.com")} required type="email" value={form.email} />
              <Icon name="mail" size={20} />
            </span>
          </label>

          <label>{t("Contraseña")}<span className="input-wrap">
              <input autoComplete="new-password" name="password" onChange={updateField} placeholder="********" required type={visiblePasswords.password ? "text" : "password"} value={form.password} aria-describedby="password-rule" />
              <button
                aria-label={visiblePasswords.password ? t("Ocultar contraseña") : t("Mostrar contraseña")}
                className="password-toggle"
                onClick={() => togglePassword("password")}
                type="button"
              >
                <Icon name="eye" size={20} />
              </button>
            </span>
          </label>

          <small className="field-note" id="password-rule">{t("Usa al menos 8 caracteres.")}</small>

          <label>{t("Confirmar contraseña")}<span className="input-wrap">
              <input autoComplete="new-password" name="confirmPassword" onChange={updateField} placeholder="********" required type={visiblePasswords.confirmPassword ? "text" : "password"} value={form.confirmPassword} />
              <button
                aria-label={visiblePasswords.confirmPassword ? t("Ocultar confirmación de contraseña") : t("Mostrar confirmación de contraseña")}
                className="password-toggle"
                onClick={() => togglePassword("confirmPassword")}
                type="button"
              >
                <Icon name="eye" size={20} />
              </button>
            </span>
          </label>

          <PixelButton className="full-width" disabled={submitting} type="submit">
            {submitting ? t("Creando...") : t("Crear cuenta")}
          </PixelButton>
        </form>

        <p className="auth-switch">{t("¿Ya tienes cuenta?")}{" "}<Link to="/login">{t("Inicia sesión")}</Link>
        </p>
      </section>
    </main>
  );
}

export default Register;
