import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import AnimalFields from "../components/AnimalFields";
import AppShell from "../components/AppShell";
import PixelButton from "../components/PixelButton";
import StatusPanel from "../components/StatusPanel";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { useTranslation } from "../i18n/useTranslation";
import { api } from "../services/api";

/** Only the player who discovered the animal can correct it. The server checks this too. */
export default function EditAnimal() {
  const { t } = useTranslation();
  const { animalId } = useParams();
  const navigate = useNavigate();
  const { loadAchievements, loadAnimalDetail, loadAnimals, loadCurrentUser } = usePawTrack();
  const [form, setForm] = useState(null);
  const [blocked, setBlocked] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const back = `/animals/${animalId}`;

  useEffect(() => {
    let active = true;
    loadAnimalDetail(animalId).then((animal) => {
      if (!active) return;
      if (!animal.isDiscoverer) setBlocked("Solo quien descubrió a este animal puede editarlo.");
      else setForm({ breed: animal.breedId ?? "", color: animal.color, name: animal.customName, species: animal.species });
    }).catch((failure) => { if (active) setBlocked(failure.message); });
    return () => { active = false; };
  }, [animalId, loadAnimalDetail]);

  const update = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, ...(name === "species" ? { breed: "" } : {}), [name]: value }));
  };
  const submit = async (event) => {
    event.preventDefault();
    if (!form.color.trim()) { setError("Escribe el color principal del animal."); return; }
    setSaving(true);
    setError("");
    try {
      await api.updateAnimal(animalId, { color_principal: form.color.trim(), especie: form.species, nombre: form.name.trim() || null, raza: form.breed || null });
      // A different breed can change the collection and the achievements.
      Promise.allSettled([loadAnimals(), loadCurrentUser(), loadAchievements()]);
      navigate(back, { replace: true });
    } catch (failure) {
      setError(failure.message);
      setSaving(false);
    }
  };

  return <AppShell><TopBar backTo={back} title={t("Editar animal")} />
    {!form ? <StatusPanel message={t(blocked || "Cargando detalle...")} type={blocked ? "error" : "loading"} /> :
      <form className="catch-form" onSubmit={submit} noValidate>
        <AnimalFields form={form} onChange={update} />
        <p className="place-note">{t("Los cambios se verán para todos los jugadores.")}</p>
        {error && <p className="form-message error" role="alert">{t(error)}</p>}
        <PixelButton className="full-width" type="submit" disabled={saving}>{saving ? t("Guardando...") : t("Guardar cambios")}</PixelButton>
        <PixelButton className="full-width" variant="secondary" to={back}>{t("Cancelar")}</PixelButton>
      </form>}
  </AppShell>;
}
