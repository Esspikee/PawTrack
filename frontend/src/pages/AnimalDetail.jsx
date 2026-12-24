import { useTranslation } from "../i18n/useTranslation";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AppShell from "../components/AppShell";
import HeartOrnament from "../components/HeartOrnament";
import Icon from "../components/Icon";
import PetAvatar from "../components/PetAvatar";
import PlaceMap from "../components/PlaceMap";
import PixelButton from "../components/PixelButton";
import ReportButton from "../components/ReportButton";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";

function AnimalDetail() {
  const { t, count, relativeTime, animalName } = useTranslation();
  const { animalId } = useParams();
  const { loadAnimalDetail } = usePawTrack();
  const [animal, setAnimal] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => {
        if (active) {
          setLoading(true);
          setError("");
        }
        return loadAnimalDetail(animalId);
      })
      .then((result) => { if (active) setAnimal(result); })
      .catch((loadError) => { if (active) setError(loadError.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [animalId, loadAnimalDetail]);

  if (loading) return <AppShell><TopBar backTo="/animals" title={t("Animal")} /><StatusPanel message={t("Cargando detalle...")} /></AppShell>;
  if (error || !animal) return <AppShell><TopBar backTo="/animals" title={t("Animal")} /><StatusPanel message={error || t("Animal no encontrado.")} type="error" /></AppShell>;

  return (
    <AppShell>
      <TopBar backTo="/animals" title={animalName(animal)} />

      <section className="detail-hero">
        <HeartOrnament />
        <div className="detail-scene">
          {animal.photoUrl ? <img alt={animalName(animal)} className="detail-photo" src={animal.photoUrl} /> : <PetAvatar size="xl" type={animal.avatar} />}
        </div>
        <div className="detail-title">
          <span><strong>{animalName(animal)}</strong><small>ID {animal.id.slice(0, 8)}</small></span>
          <span className="sighting-pill"><Icon name="mapPin" size={14} />{count(animal.sightings, "avistamiento", "avistamientos")}</span>
        </div>
      </section>

      <section className="detail-copy">
        <div className="two-col">
          <span><small>{t("Raza")}</small><strong>{animal.breed ? t(animal.breed) : t("Raza sin identificar")}</strong></span>
          <span><small>{t("Color principal")}</small><strong>{animal.color}</strong></span>
          <span><small>{t("Actualizado")}</small><strong>{relativeTime(animal.lastSeenAt)}</strong></span>
        </div>
        <span><small>{t("Descripción reciente")}</small><p>{animal.description || t("Sin descripción disponible.")}</p></span>
        <span><small>{t("Confirmaciones")}</small><p>{animal.confirmations}</p></span>
      </section>

      <section className="detail-place"><h2>{t("Dónde se vio")}</h2><PlaceMap place={animal} /></section>

      <div className="stack-actions">
        <PixelButton className="full-width" to={`/catch/${animal.id}`}>{t("Lo veo ahora")}</PixelButton>
        <PixelButton className="full-width" to={`/animals/${animal.id}/history`} variant="secondary">{t("Ver historial")}</PixelButton>
        {animal.isDiscoverer && <PixelButton className="full-width" to={`/animals/${animal.id}/edit`} variant="secondary">{t("Editar animal")}</PixelButton>}
      </div>

      <Link className="inline-action" to="/animals">{t("Ver otros animales")}</Link>
      <ReportButton key={animal.id} type="animal" id={animal.id} label="Reportar este animal" />
    </AppShell>
  );
}

export default AnimalDetail;
