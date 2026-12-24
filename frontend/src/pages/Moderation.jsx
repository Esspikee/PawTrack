import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AppShell from "../components/AppShell";
import PixelButton from "../components/PixelButton";
import ServerStatus from "../components/ServerStatus";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { reasonLabel } from "../data/reportReasons";
import { useTranslation } from "../i18n/useTranslation";
import { api, assetUrl } from "../services/api";

export default function Moderation() {
  const { t, count, dateTime } = useTranslation();
  const { loadAnimals } = usePawTrack();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => Promise.all([api.listReports(), api.listBlocked()])
    .then(([cases, blocked]) => { setData({ cases, blocked }); setError(""); })
    .catch((failure) => setError(failure.message)), []);
  useEffect(() => { load(); }, [load]);

  const act = async (request, question) => {
    if (question && !window.confirm(question)) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      setNotice((await request()).mensaje);
      await Promise.allSettled([load(), loadAnimals()]);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };

  const removeQuestion = (item) => item.tipo === "animal"
    ? t("¿Eliminar a {0} con {1}, también de otros jugadores? No se puede deshacer.", { 0: item.animal, 1: count(item.total_avistamientos, "avistamiento", "avistamientos") })
    : t("¿Eliminar este avistamiento de {0}? No se puede deshacer.", { 0: item.animal });

  if (!data) return <AppShell><TopBar backTo="/settings" title={t("Reportes")} /><StatusPanel message={error ? t(error) : t("Cargando reportes...")} type={error ? "error" : "loading"} action={error ? load : undefined} /></AppShell>;
  return <AppShell>
    <TopBar backTo="/settings" title={t("Reportes")} />
    {notice && <p className="shop-notice" role="status">{t(notice)}</p>}
    {error && <p className="form-message error" role="alert">{t(error)}</p>}
    {data.cases.length === 0 && <StatusPanel message={t("No hay reportes pendientes.")} />}
    {data.cases.map((item) => <article className="report-case pixel-panel" key={item.tipo + item.id_objeto}>
      <h2>{item.animal}</h2>
      <p>{item.tipo === "animal" ? t("Animal registrado por {0}", { 0: item.autor }) : t("Avistamiento de {0}", { 0: item.autor })}</p>
      {item.foto_url && <img src={assetUrl(item.foto_url)} alt={t("Foto reportada")} />}
      {item.descripcion && <p>“{item.descripcion}”</p>}
      <ul>{item.reportes.map((report, index) => <li key={index}><strong>{t(reasonLabel(report.motivo))}</strong>{report.detalle && <span>{report.detalle}</span>}<small>{dateTime(report.fecha_creacion).date}</small></li>)}</ul>
      <Link className="inline-action" to={`/animals/${item.id_animal}`}>{t("Ver animal")}</Link>
      <PixelButton className="full-width" variant="secondary" disabled={busy} onClick={() => act(() => api.settleReport(item.tipo, item.id_objeto, "descartar"))}>{t("Está bien, descartar")}</PixelButton>
      <PixelButton className="full-width danger-action" disabled={busy} onClick={() => act(() => api.settleReport(item.tipo, item.id_objeto, "eliminar"), removeQuestion(item))}>{t("Eliminar contenido")}</PixelButton>
      {!item.autor_es_admin && <PixelButton className="full-width danger-action" disabled={busy} onClick={() => act(() => api.settleReport(item.tipo, item.id_objeto, "bloquear"), `${removeQuestion(item)} ${t("{0} no podrá volver a entrar.", { 0: item.autor })}`)}>{t("Eliminar y bloquear a {0}", { 0: item.autor })}</PixelButton>}
    </article>)}
    {data.blocked.length > 0 && <section className="profile-stats settings-panel">
      <h2>{t("Jugadores bloqueados")}</h2>
      {data.blocked.map((user) => <div className="blocked-row" key={user.id_usuario}><strong>{user.username}</strong>
        <button className="mini-pixel-button" type="button" disabled={busy} aria-label={t("Desbloquear a {0}", { 0: user.username })} onClick={() => act(() => api.unblockUser(user.id_usuario))}>{t("Desbloquear")}</button></div>)}
    </section>}
    <ServerStatus />
  </AppShell>;
}
