import { useTranslation } from "../i18n/useTranslation";
import { useState } from "react";
import { Link } from "react-router-dom";
import PixelButton from "../components/PixelButton";
import RecoveryCode from "../components/RecoveryCode";
import TopBar from "../components/TopBar";
import { api } from "../services/api";
import { passwordProblem } from "../utils/password";

export default function Recover() {
  const { t } = useTranslation();
  const [form, setForm] = useState({ code: "", confirmPassword: "", email: "", password: "" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [newCode, setNewCode] = useState("");
  const update = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };
  const submit = async (event) => {
    event.preventDefault();
    const problem = passwordProblem(form.password, form.confirmPassword);
    if (problem) { setError(problem); return; }
    setError("");
    setSubmitting(true);
    try {
      const result = await api.recoverAccount({ codigo: form.code.trim(), email: form.email.trim(), password_nueva: form.password });
      setNewCode(result.codigo_recuperacion);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setSubmitting(false);
    }
  };
  return <main className="auth-screen">
    <TopBar backTo="/login" title={t("Recuperar cuenta")} />
    <section className="auth-card">
      {newCode ? <>
        <p className="form-message success" role="status">{t("Tu contraseña cambió. El código anterior ya no sirve.")}</p>
        <RecoveryCode code={newCode} />
        <PixelButton className="full-width" to="/login">{t("Ya lo guardé, iniciar sesión")}</PixelButton>
      </> : <>
        <form className="auth-form" onSubmit={submit}>
          {error && <p className="form-message error" role="alert">{t(error)}</p>}
          <label>{t("Correo electrónico")}<span className="input-wrap"><input autoComplete="email" name="email" onChange={update} placeholder={t("ejemplo@correo.com")} required type="email" value={form.email} /></span></label>
          <label>{t("Código de recuperación")}<span className="input-wrap"><input autoCapitalize="characters" autoComplete="off" maxLength={40} name="code" onChange={update} required spellCheck={false} type="text" value={form.code} /></span></label>
          <label>{t("Contraseña nueva")}<span className="input-wrap"><input autoComplete="new-password" minLength={8} name="password" onChange={update} required type="password" value={form.password} /></span></label>
          <label>{t("Confirmar contraseña")}<span className="input-wrap"><input autoComplete="new-password" name="confirmPassword" onChange={update} required type="password" value={form.confirmPassword} /></span></label>
          <PixelButton className="full-width" disabled={submitting} type="submit">{submitting ? t("Conectando...") : t("Cambiar contraseña")}</PixelButton>
        </form>
        <p className="auth-switch">{t("El código apareció al crear tu cuenta, o en Configuración.")}{" "}<Link to="/login">{t("Inicia sesión")}</Link></p>
      </>}
    </section>
  </main>;
}
