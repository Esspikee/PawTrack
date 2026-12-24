import { useTranslation } from "../i18n/useTranslation";
import { useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import AnimalFields from "../components/AnimalFields";
import AnimalPhoto from "../components/AnimalPhoto";
import AppShell from "../components/AppShell";
import CatchCamera from "../components/CatchCamera";
import CatchResult from "../components/CatchResult";
import Icon from "../components/Icon";
import PixelButton from "../components/PixelButton";
import TopBar from "../components/TopBar";
import { usePawTrack } from "../context/usePawTrack";
import { useGeolocation } from "../hooks/useGeolocation";
import { api, assetUrl } from "../services/api";
import { clearDraft, readDraft, saveDraft } from "../utils/catchDraft";
import { sortNearby } from "../utils/nearby";

const DEFAULT_RULES = { permite_archivos: false, precision_maxima_m: 150, radio_m: 300 };
// Other players' animals are only known by zone, so the list looks a
// zone further than the catch radius. The server makes the final decision with the real place.
const EMPTY_FORM = { breed: "", color: "", description: "", name: "", species: "" };

export default function Catch() {
  const { t, animalName } = useTranslation();
  const { animalId } = useParams();
  const { animals, catchAnimal, currentUser, loadAnimalDetail, loadAnimalsNear } = usePawTrack();
  const userId = currentUser?.id;
  const [draft] = useState(() => readDraft(userId, animalId));
  const { accuracy, coordinates, locate, locating, locationError } = useGeolocation();
  const [rules, setRules] = useState(DEFAULT_RULES);
  const [photo, setPhoto] = useState(() => (draft?.photo ? { ...draft.photo, error: "", preview: assetUrl(draft.photo.url) } : null)); // { file, preview, url, error, takenAt }
  const [place, setPlace] = useState(draft?.place ?? null); // Where the player was for this photo.
  const [who, setWho] = useState(draft?.who ?? "");
  const [form, setForm] = useState(() => ({ ...EMPTY_FORM, ...draft?.form }));
  const [restored, setRestored] = useState(Boolean(draft));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const photoRequest = useRef(0);
  const preview = photo?.preview;

  useEffect(() => {
    let active = true;
    api.getCatchRules().then((value) => { if (active) setRules(value); }).catch(() => {});
    return () => { active = false; };
  }, []);
  useEffect(() => { loadAnimalsNear(place ?? coordinates); }, [coordinates, loadAnimalsNear, place]);
  // The animal in the address can be missing from the list, which only has the closest ones.
  const listed = animals.find((animal) => animal.id === animalId);
  const missing = Boolean(animalId) && !listed;
  const [fetched, setFetched] = useState(null);
  useEffect(() => {
    if (!missing) return undefined;
    let active = true;
    loadAnimalDetail(animalId).then((animal) => { if (active) setFetched(animal); }).catch(() => {});
    return () => { active = false; };
  }, [animalId, loadAnimalDetail, missing]);
  const requested = listed ?? (fetched?.id === animalId ? fetched : undefined);
  useEffect(() => {
    if (result) clearDraft();
    else saveDraft(userId, animalId, { form, photo, place, who });
  }, [animalId, form, photo, place, result, userId, who]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const nearby = useMemo(() => {
    if (!place) return [];
    const reach = (animal) => (rules.radio_m + place.accuracy + (animal.zoneRadius ?? 0)) / 1000;
    return sortNearby(animals, place).filter((animal) => animal.id !== animalId && animal.distance != null && animal.distance <= reach(animal));
  }, [animalId, animals, place, rules.radio_m]);
  const choices = requested ? [requested, ...nearby] : nearby;
  const chosen = who || (requested ? requested.id : place && !nearby.length ? "new" : "");
  const isNew = chosen === "new";
  const precise = Boolean(place) && place.accuracy <= rules.precision_maxima_m;

  const upload = async (file, request) => {
    try {
      const { url } = await api.uploadImage(file);
      if (photoRequest.current === request) setPhoto((current) => ({ ...current, error: "", url }));
    } catch (failure) {
      if (photoRequest.current === request) setPhoto((current) => ({ ...current, error: failure.message }));
    }
  };
  const findPlace = async (request = photoRequest.current) => {
    const position = await locate({ fresh: true });
    if (position && photoRequest.current === request) setPlace(position);
  };
  const takePhoto = (file) => {
    const request = photoRequest.current + 1;
    photoRequest.current = request;
    setError("");
    setPlace(null);
    setPhoto({ error: "", file, preview: URL.createObjectURL(file), takenAt: Date.now(), url: "" });
    upload(file, request);
    findPlace(request);
  };
  const retake = () => { photoRequest.current += 1; setPhoto(null); setPlace(null); setError(""); };
  const again = () => { retake(); setRestored(false); setResult(null); setForm(EMPTY_FORM); setWho(""); };
  const update = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, ...(name === "species" ? { breed: "" } : {}), [name]: value }));
  };

  const submit = async (event) => {
    event.preventDefault();
    if (submitting || !photo?.url || !precise) return;
    if (!chosen) { setError(t("Elige qué animal viste, o márcalo como nuevo.")); return; }
    if (isNew && !form.species) { setError(t("Elige si es un perro o un gato.")); return; }
    if (isNew && !form.color.trim()) { setError(t("Escribe el color principal del animal.")); return; }
    setError("");
    setSubmitting(true);
    try {
      setResult(await catchAnimal({
        descripcion: form.description.trim() || null,
        foto_url: photo.url,
        latitud: Number(place.latitude),
        longitud: Number(place.longitude),
        precision_m: place.accuracy,
        zona_horaria: Intl.DateTimeFormat().resolvedOptions().timeZone || null,
        ...(isNew ? {
          color_principal: form.color.trim(), especie: form.species, nombre: form.name.trim() || null, raza: form.breed || null,
        } : { id_animal: chosen }),
      }));
      window.scrollTo?.(0, 0);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (result) return <AppShell><TopBar backTo="/dashboard" title={t("Captura")} />
    <CatchResult result={result} photo={photo?.preview} onAgain={again} />
  </AppShell>;

  if (!photo) return <AppShell><TopBar backTo="/animals" title={t("Capturar animal")} />
    <p className="catch-intro">{requested ? t("Acércate a {0} y tómale una foto.", { 0: animalName(requested) }) : t("Acércate a un perro o gato y tómale una foto.")}</p>
    {restored && <p className="shop-notice" role="status">{t("Guardamos lo que habías escrito. Toma otra foto para terminar.")}</p>}
    <CatchCamera allowFiles={rules.permite_archivos} onPhoto={takePhoto} />
    <p className={`catch-gps ${coordinates.latitude ? "ready" : ""}`}><Icon name="mapPin" size={18} />{locating ? t("Buscando ubicación...") : coordinates.latitude && accuracy != null ? t("Ubicación lista (±{0} m)", { 0: Math.round(accuracy) }) : t("Usaremos tu ubicación al tomar la foto.")}</p>
    {locationError && <p className="form-message warning">{t(locationError)}</p>}
  </AppShell>;

  const waiting = locating || (!photo.url && !photo.error);
  return <AppShell><TopBar backTo="/animals" title={t("Capturar animal")} />
    <form className="catch-form" onSubmit={submit} noValidate>
      {restored && photo.url && !photo.file && <p className="shop-notice" role="status">{t("Recuperamos tu captura sin terminar.")}</p>}
      <div className="catch-preview"><img src={photo.preview} alt={t("Vista previa de la foto")} />
        <button className="mini-pixel-button" type="button" disabled={submitting} onClick={retake}><Icon name="camera" size={16} />{t("Repetir foto")}</button></div>
      {photo.error && <div className="form-message error" role="alert"><p>{t(photo.error)}</p><button className="mini-pixel-button" type="button" onClick={() => { setPhoto((current) => ({ ...current, error: "" })); upload(photo.file, photoRequest.current); }}>{t("Reintentar")}</button></div>}
      {!locating && !precise && <div className="form-message warning" role="alert"><p>{place ? t("Tu ubicación no es lo bastante precisa (±{0} m). Sal a un lugar abierto.", { 0: Math.round(place.accuracy) }) : t(locationError || "Necesitamos tu ubicación para la captura.")}</p><button className="mini-pixel-button" type="button" onClick={() => findPlace()}>{t("Localizar")}</button></div>}

      <fieldset className="catch-who"><legend>{t("¿Quién es?")}</legend>
        {choices.map((animal) => <label key={animal.id}><input type="radio" name="who" value={animal.id} checked={chosen === animal.id} onChange={() => setWho(animal.id)} />
          <span><AnimalPhoto animal={animal} /><span><strong>{animalName(animal)}</strong><small>{t(animal.species)} · {animal.breed ? t(animal.breed) : animal.color}</small></span></span></label>)}
        <label><input type="radio" name="who" value="new" checked={isNew} onChange={() => setWho("new")} /><span><Icon name="plus" size={26} /><span><strong>{t("Es un animal nuevo")}</strong><small>{t("Nadie lo ha registrado aquí")}</small></span></span></label>
      </fieldset>

      {isNew && <AnimalFields form={form} onChange={update} />}
      {chosen && <label className="catch-field">{t("Descripción (opcional)")}<textarea name="description" maxLength={255} rows={2} placeholder={t("Collar, marcas o comportamiento...")} value={form.description} onChange={update} /></label>}
      {error && <p className="form-message error" role="alert">{t(error)}</p>}
      <PixelButton className="full-width" type="submit" disabled={submitting || waiting || !photo.url || !precise} icon={<Icon name="paw" size={23} />}>
        {submitting ? t("Capturando...") : locating ? t("Buscando ubicación...") : waiting ? t("Subiendo foto...") : t("Capturar")}
      </PixelButton>
    </form>
  </AppShell>;
}
