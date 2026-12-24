import { useTranslation } from "../i18n/useTranslation";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import DeleteSightingButton from "../components/DeleteSightingButton";
import AppShell from "../components/AppShell";
import HeartOrnament from "../components/HeartOrnament";
import Icon from "../components/Icon";
import PixelButton from "../components/PixelButton";
import ReportButton from "../components/ReportButton";
import { PlaceToggle } from "../components/PlaceMap";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { useGeolocation } from "../hooks/useGeolocation";
import { api } from "../services/api";

function AnimalHistory() {
  const { t, count, dateTime, animalName } = useTranslation();
  const { animalId } = useParams();
  const navigate = useNavigate();
  const { currentUser, loadAnimalDetail, loadAnimals, loadCurrentUser, loadHistory } = usePawTrack();
  const [animal, setAnimal] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionId, setActionId] = useState("");
  const [notice, setNotice] = useState("");
  const { locate, locationError } = useGeolocation({ auto: false });

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => {
        if (active) {
          setLoading(true);
          setError("");
          setActionError("");
        }
        return Promise.all([loadAnimalDetail(animalId), loadHistory(animalId)]);
      })
      .then(([animalResult, historyResult]) => {
        if (active) {
          setAnimal(animalResult);
          setHistory(historyResult);
        }
      })
      .catch((loadError) => { if (active) setError(loadError.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [animalId, loadAnimalDetail, loadHistory]);

  const toggleConfirmation = async (event) => {
    setActionId(event.id);
    setActionError("");
    setNotice("");
    try {
      if (event.confirmedByMe) await api.unconfirmSighting(event.id);
      else {
        const place = await locate({ fresh: true });
        if (!place) return; // locationError says why.
        await api.confirmSighting(event.id, { latitud: Number(place.latitude), longitud: Number(place.longitude), precision_m: place.accuracy ?? 0 });
        setNotice(t("Confirmado. +1 XP para ti y para quien lo registró."));
      }
      setHistory((items) => items.map((item) => item.id === event.id ? {
        ...item,
        confirmedByMe: !item.confirmedByMe,
        confirmations: Math.max(0, item.confirmations + (item.confirmedByMe ? -1 : 1)),
      } : item));
      await Promise.allSettled([loadAnimals(), loadCurrentUser()]);
    } catch (actionFailure) {
      setActionError(actionFailure.message);
    } finally {
      setActionId("");
    }
  };

  if (loading) return <AppShell><TopBar backTo={`/animals/${animalId}`} title={t("Historial")} /><StatusPanel message={t("Cargando historial...")} /></AppShell>;
  if (error || !animal) return <AppShell><TopBar backTo="/animals" title={t("Historial")} /><StatusPanel message={error || t("Historial no disponible.")} type="error" /></AppShell>;

  return (
    <AppShell>
      <TopBar backTo={`/animals/${animal.id}`} title={t("Historial")} />

      <section className="history-summary">
        <HeartOrnament />
        <Icon name="mapPin" />
        <span><strong>{animalName(animal)}</strong><small>{count(history.length, "registro de avistamiento", "registros de avistamiento")}</small></span>
      </section>

      {currentUser && history.some((event) => !event.isMine) && <p className="place-note">{t("¿Lo ves tú también? Confirma un avistamiento cuando estés cerca del lugar.")}</p>}
      {notice && <p className="shop-notice" role="status">{notice}</p>}
      {locationError && <p className="form-message warning" role="alert">{t(locationError)}</p>}
      {actionError && <p className="form-message error" role="alert">{t(actionError)}</p>}

      <section className="history-list">
        {history.map((event) => {
          return (
            <article className="history-row" key={event.id}>
              <div className="history-dot" />
              <span>
                <strong>{dateTime(event.createdAt).date}</strong>
                <small>{dateTime(event.createdAt).time}{event.isMine ? ` · ${t("Tu avistamiento")}` : ""}</small>
                <p>{event.description || t("Sin descripción.")}</p>
                {event.photoUrl && <img alt={t("Avistamiento")} className="history-photo" src={event.photoUrl} />}
                <small>{count(event.confirmations, "confirmación", "confirmaciones")}</small>
                <PlaceToggle place={event} />
                <div className="history-actions">
                  {currentUser && !event.isMine && (
                    <button className={`mini-pixel-button ${event.confirmedByMe ? "active" : ""}`} disabled={actionId === event.id} onClick={() => toggleConfirmation(event)} type="button">
                      <Icon name="star" size={14} />{actionId === event.id && !event.confirmedByMe ? t("Comprobando...") : event.confirmedByMe ? t("Retirar") : t("Confirmar")}
                    </button>
                  )}
                  <DeleteSightingButton sighting={event} onDeleted={(deleted, result) => {
                    setHistory((items) => items.filter((item) => item.id !== deleted.id));
                    if (result.animal_eliminado) navigate("/animals", { replace: true });
                  }} />
                </div>
                {currentUser && !event.isMine && <ReportButton type="avistamiento" id={event.id} label="Reportar" />}
              </span>
            </article>
          );
        })}
      </section>

      <PixelButton className="full-width" to={`/catch/${animal.id}`}>{t("Lo veo ahora")}</PixelButton>
      <Link className="inline-action" to={`/animals/${animal.id}`}>{t("Volver al detalle")}</Link>
    </AppShell>
  );
}

export default AnimalHistory;
