import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "../i18n/useTranslation";
import { API_BASE_URL, api } from "../services/api";

/** Technical details for administrators. Players never see them. */
export default function ServerStatus() {
  const { t } = useTranslation();
  const [state, setState] = useState({ health: null, error: "" });
  const check = useCallback(() => api.health().then((health) => setState({ health, error: "" }))
    .catch((failure) => setState({ health: null, error: failure.message })), []);
  useEffect(() => { check(); }, [check]);
  const { health, error } = state;
  const rows = [
    ["Estado", error ? t(error) : health ? t("Funciona") : t("Comprobando...")],
    ["Dirección", API_BASE_URL || window.location.origin],
    ["Ambiente", health?.environment || t("No disponible")],
    ["Versión", health?.version && health.version !== "unknown" ? health.version : t("No disponible")],
  ];
  return <section className="profile-stats settings-panel">
    <h2>{t("Servidor")}</h2>
    {rows.map(([label, value]) => <div className="settings-copy-row" key={label}><small>{t(label)}</small><strong>{value}</strong></div>)}
    <button className="mini-pixel-button" type="button" onClick={check}>{t("Comprobar otra vez")}</button>
  </section>;
}
