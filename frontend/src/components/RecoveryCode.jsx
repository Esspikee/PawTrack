import { useTranslation } from "../i18n/useTranslation";
import { useState } from "react";

export default function RecoveryCode({ code }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(code); setCopied(true); } catch { setCopied(false); }
  };
  return <section className="recovery-code" aria-label={t("Código de recuperación")}>
    <h2>{t("Guarda tu código de recuperación")}</h2>
    <p>{t("Es la única forma de entrar si olvidas tu contraseña. Solo lo mostramos esta vez.")}</p>
    <output>{code}</output>
    {navigator.clipboard && <button className="mini-pixel-button" type="button" onClick={copy}>{copied ? t("Copiado") : t("Copiar código")}</button>}
  </section>;
}
