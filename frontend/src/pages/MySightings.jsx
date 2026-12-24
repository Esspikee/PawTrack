import { useTranslation } from "../i18n/useTranslation";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AppShell from "../components/AppShell";
import DeleteSightingButton from "../components/DeleteSightingButton";
import { PlaceToggle } from "../components/PlaceMap";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { api } from "../services/api";
import { mapAnimal, mapSighting } from "../utils/dataMappers";

export default function MySightings() {
  const { t, animalName, dateTime } = useTranslation();
  const { currentUser } = usePawTrack();
  const [animals, setAnimals] = useState([]);
  const [sightings, setSightings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) { setLoading(true); setError(""); }
      return Promise.all([api.getMyAnimals(), api.getMySightings()]);
    }).then(([mine, rows]) => {
      if (active) { setAnimals(mine.map(mapAnimal)); setSightings(rows.map(mapSighting)); }
    }).catch((failure) => { if (active) setError(failure.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [currentUser?.id, attempt]);

  return <AppShell>
    <TopBar backTo="/profile" title={t("Mis avistamientos")} />
    {notice && <p role="status">{t(notice)}</p>}
    {loading ? <StatusPanel message={t("Cargando tus avistamientos...")} /> : error ?
      <StatusPanel message={t(error)} type="error" action={() => setAttempt((value) => value + 1)} /> :
      sightings.length === 0 ? <StatusPanel message={t("Aún no tienes avistamientos. Tus próximos registros aparecerán aquí.")} /> :
      <section className="my-sightings-list" aria-label={t("Tus avistamientos")}>
        {sightings.map((sighting) => <article className="my-sighting-card" key={sighting.id}>
          <Link className="inline-action" to={`/animals/${sighting.animalId}`}>
            {animals.some((animal) => animal.id === sighting.animalId) ? animalName(animals.find((animal) => animal.id === sighting.animalId)) : t("Ver animal")}
          </Link>
          <small>{dateTime(sighting.createdAt).date} · {dateTime(sighting.createdAt).time}</small>
          <p>{sighting.description || t("Sin descripción.")}</p>
          {sighting.photoUrl && <img className="history-photo" src={sighting.photoUrl} alt={t("Tu avistamiento")} />}
          <PlaceToggle place={sighting} />
          <DeleteSightingButton sighting={sighting} onDeleted={(deleted) => {
            setSightings((items) => items.filter((item) => item.id !== deleted.id));
            setNotice(t("Avistamiento eliminado."));
          }} />
        </article>)}
      </section>}
  </AppShell>;
}
