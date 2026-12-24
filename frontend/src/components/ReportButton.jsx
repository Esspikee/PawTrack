import { useId, useState } from "react";
import { REPORT_REASONS } from "../data/reportReasons";
import { useTranslation } from "../i18n/useTranslation";
import { api } from "../services/api";
import PixelButton from "./PixelButton";

export default function ReportButton({ type, id, label }) {
  const { t } = useTranslation();
  const name = useId();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [detail, setDetail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    if (!reason) { setError("Elige un motivo."); return; }
    setBusy(true);
    setError("");
    try {
      setNotice((await api.report({ tipo: type, id_objeto: id, motivo: reason, detalle: detail })).mensaje);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };

  if (notice) return <p className="report-notice" role="status">{t(notice)}</p>;
  if (!open) return <button className="mini-pixel-button report-button" type="button" onClick={() => setOpen(true)}>{t(label)}</button>;
  return <form className="catch-form report-form" onSubmit={submit}>
    <fieldset>
      <legend>{t("¿Qué pasa?")}</legend>
      {REPORT_REASONS.map((item) => <label key={item.id}>
        <input type="radio" name={name} value={item.id} checked={reason === item.id} onChange={() => setReason(item.id)} />{t(item.label)}
      </label>)}
    </fieldset>
    <label className="catch-field">{t("Detalles (opcional)")}<textarea maxLength={255} rows={2} value={detail} onChange={(event) => setDetail(event.target.value)} /></label>
    {error && <p className="form-message error" role="alert">{t(error)}</p>}
    <div className="report-actions">
      <PixelButton disabled={busy} type="submit">{t("Enviar reporte")}</PixelButton>
      <PixelButton variant="secondary" onClick={() => setOpen(false)}>{t("Cancelar")}</PixelButton>
    </div>
  </form>;
}
