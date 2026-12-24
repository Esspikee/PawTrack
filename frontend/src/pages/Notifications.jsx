import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import AnimalCard from "../components/AnimalCard";
import AnimalPhoto from "../components/AnimalPhoto";
import AppShell from "../components/AppShell";
import Icon from "../components/Icon";
import PixelButton from "../components/PixelButton";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import AchievementBadge from "../components/codex/AchievementBadge";
import { usePawTrack } from "../context/usePawTrack";
import { useGeolocation } from "../hooks/useGeolocation";
import { useTranslation } from "../i18n/useTranslation";
import { api } from "../services/api";
import { mapActivity } from "../utils/dataMappers";
import { sortNearby, validPosition } from "../utils/nearby";

const NEARBY_KM = 2;
const NEARBY_DAYS = 7;

function NearbyFinds() {
  const { t } = useTranslation();
  const { animals, loadAnimalsNear } = usePawTrack();
  const { coordinates, locate, locating, locationError } = useGeolocation({ auto: false });
  useEffect(() => { loadAnimalsNear(coordinates); }, [coordinates, loadAnimalsNear]);
  const [openedAt] = useState(() => Date.now());
  const located = validPosition(coordinates);

  // Players who already allowed their location do not have to press anything.
  useEffect(() => {
    let active = true;
    navigator.permissions?.query({ name: "geolocation" })
      .then((permission) => { if (active && permission.state === "granted") locate(); }).catch(() => {});
    return () => { active = false; };
  }, [locate]);

  const finds = useMemo(() => (located ? sortNearby(animals, coordinates) : []).filter((animal) => !animal.isDiscoverer
    && animal.distance != null && animal.distance <= NEARBY_KM
    && openedAt - new Date(animal.lastSeenAt).getTime() < NEARBY_DAYS * 86400000).slice(0, 4), [animals, coordinates, located, openedAt]);

  return <section className="activity-section"><h2>{t("Vistos cerca de ti")}</h2>
    {!located ? <button type="button" className="location-link" onClick={() => locate()} disabled={locating}><Icon name="mapPin" size={16} />{locating ? t("Buscando ubicación...") : t("Usar mi ubicación")}</button>
      : finds.length ? <div className="discovery-grid">{finds.map((animal) => <AnimalCard key={animal.id} animal={animal} />)}</div>
        : <p className="place-note">{t("Nadie ha visto otros animales a menos de 2 km esta semana.")}</p>}
    {locationError && <p className="form-message warning" role="alert">{t(locationError)}</p>}
  </section>;
}

function ActivityRow({ item }) {
  const { t, animalName, relativeTime } = useTranslation();
  const { animal, achievement } = item;
  const text = achievement ? t("Desbloqueaste el logro {0}", { 0: t(achievement.label) })
    : t(item.type === "confirmacion" ? "Alguien confirmó tu avistamiento de {0}" : "Otro jugador vio a {0}", { 0: animalName(animal) });
  const reward = achievement ? `+${achievement.points} ${t("Patitas")}` : item.xp ? `+${item.xp} XP` : "";
  return <li><Link className="activity-row" to={achievement ? "/codex/achievements" : `/animals/${animal.id}/history`}>
    <span className="activity-picture" aria-hidden="true">{achievement ? <AchievementBadge achievement={achievement} /> : <AnimalPhoto animal={animal} />}</span>
    <span><strong>{text}</strong><small>{relativeTime(item.date)}{reward && <> · <b>{reward}</b></>}</small></span>
  </Link></li>;
}

export default function Notifications() {
  const { t } = useTranslation();
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    api.getActivity().then((rows) => { if (active) { setItems(rows.map(mapActivity)); setError(""); } })
      .catch((failure) => { if (active) setError(failure.message); });
    return () => { active = false; };
  }, [attempt]);

  return <AppShell><TopBar backTo="/dashboard" title={t("Actividad")} />
    <section className="activity-section"><h2>{t("Lo que pasó")}</h2>
      {error ? <StatusPanel message={t(error)} type="error" action={() => { setError(""); setAttempt((value) => value + 1); }} />
        : !items ? <StatusPanel message={t("Revisando actividad...")} />
          : items.length ? <ul className="activity-list">{items.map((item, index) => <ActivityRow key={index} item={item} />)}</ul>
            : <><p className="place-note">{t("Aquí verás tus logros, las confirmaciones de tus avistamientos y cuándo otros ven a tus animales.")}</p><PixelButton className="full-width" to="/catch">{t("Capturar animal")}</PixelButton></>}
    </section>
    <NearbyFinds />
  </AppShell>;
}
