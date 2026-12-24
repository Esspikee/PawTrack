import { useTranslation } from "../i18n/useTranslation";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import AppShell from "../components/AppShell";
import HeartOrnament from "../components/HeartOrnament";
import Icon from "../components/Icon";
import PixelButton from "../components/PixelButton";
import RecoveryCode from "../components/RecoveryCode";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { api } from "../services/api";

function RecoverySettings() {
  const { t } = useTranslation();
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      setCode((await api.renewRecoveryCode(password)).codigo_recuperacion);
      setPassword("");
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };
  return <section className="profile-stats settings-panel">
    <h2>{t("Recuperar cuenta")}</h2>
    {code ? <RecoveryCode code={code} /> : <form className="recovery-form" onSubmit={submit}>
      <p className="settings-note">{t("Crea un código para entrar si olvidas tu contraseña. Un código nuevo reemplaza al anterior.")}</p>
      <label className="catch-field">{t("Tu contraseña actual")}<input autoComplete="current-password" required type="password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
      {error && <p className="form-message error" role="alert">{t(error)}</p>}
      <PixelButton className="full-width" disabled={busy} type="submit" variant="secondary">{busy ? t("Conectando...") : t("Crear código")}</PixelButton>
    </form>}
  </section>;
}

function DeleteAccount({ onDeleted }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event) => {
    event.preventDefault();
    if (!window.confirm(t("¿Eliminar tu cuenta para siempre? No se puede deshacer."))) return;
    setBusy(true);
    setError("");
    try {
      await api.deleteAccount(password);
      window.alert(t("Tu cuenta se eliminó."));
      onDeleted();
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  };
  return <section className="profile-stats settings-panel">
    <h2>{t("Eliminar cuenta")}</h2>
    <p className="settings-note">{t("Borra tu cuenta, tus fotos, tus avistamientos y tus Patitas. Los animales que otros jugadores también vieron siguen en el mapa, sin tus datos.")}</p>
    {!open ? <PixelButton className="full-width" variant="secondary" onClick={() => setOpen(true)}>{t("Quiero eliminar mi cuenta")}</PixelButton> :
      <form className="recovery-form" onSubmit={submit}>
        <label className="catch-field">{t("Escribe tu contraseña para eliminar la cuenta")}<input autoComplete="current-password" required type="password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        {error && <p className="form-message error" role="alert">{t(error)}</p>}
        <PixelButton className="full-width danger-action" disabled={busy} type="submit">{busy ? t("Eliminando...") : t("Eliminar mi cuenta para siempre")}</PixelButton>
        <PixelButton className="full-width" variant="secondary" onClick={() => { setOpen(false); setPassword(""); setError(""); }}>{t("Cancelar")}</PixelButton>
      </form>}
  </section>;
}

function Settings() {
  const { t } = useTranslation();
  const { currentUser, locale, languagePreference, logout, setLocale } = usePawTrack();
  const navigate = useNavigate();

  const closeSession = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <AppShell>
      <TopBar backTo="/profile" title={t("Configuración")} />

      <section className="history-summary settings-summary">
        <HeartOrnament />
        <Icon name="settings" />
        <span>
          <strong>{t("Centro PawTrack")}</strong>
          <small>{currentUser ? t("Sesión de {0}", {0: currentUser.username}) : t("Sesión comunitaria")}</small>
        </span>
      </section>

      <section className="profile-stats settings-panel">
        <h2>{t("Cuenta")}</h2>
        <div className="settings-copy-row">
          <small>{t("Usuario")}</small>
          <strong>{currentUser?.username || t("Sin usuario")}</strong>
        </div>
        <div className="settings-copy-row">
          <small>{t("Correo")}</small>
          <strong>{currentUser?.email || t("No disponible")}</strong>
        </div>
      </section>

      <RecoverySettings />

      <section className="profile-stats settings-panel">
        <h2>{t("Idioma")}</h2>
        <div className="settings-copy-row">
          <small>{t("Preferencia")}</small>
          <strong>{locale === "en" ? t("Inglés") : t("Español")}</strong>
        </div>
        <p className="settings-note">{t("Disponible en iOS y en navegador. La app guarda el idioma elegido en este dispositivo.")}</p>
        <div className="settings-language-grid" role="group" aria-label={t("Selección de idioma")}>
          {[
            { code: "es", label: t("Español") },
            { code: "en", label: t("Inglés") },
            { code: "auto", label: t("Auto") },
          ].map((option) => (
            <button
              key={option.code}
              className={`language-chip ${languagePreference === option.code ? "is-active" : ""}`}
              aria-pressed={languagePreference === option.code}
              onClick={() => setLocale(option.code)}
              type="button"
            >
              {t(option.label)}
            </button>
          ))}
        </div>
      </section>

      <DeleteAccount onDeleted={closeSession} />

      <div className="stack-actions">
        {currentUser?.isAdmin && <PixelButton className="full-width" to="/moderation">{t("Reportes y servidor")}</PixelButton>}
        <button className="menu-card settings-row danger-row" onClick={closeSession} type="button">
          <Icon name="lock" /><span><strong>{t("Cerrar sesión")}</strong><small>{t("Salir de este dispositivo")}</small></span><Icon name="chevronRight" />
        </button>
      </div>
    </AppShell>
  );
}

export default Settings;
