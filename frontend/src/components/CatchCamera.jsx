import { useTranslation } from "../i18n/useTranslation";
import { useEffect, useId, useRef, useState } from "react";
import { compressImage } from "../utils/image";
import Icon from "./Icon";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_FILE_SIZE = 10 * 1024 * 1024;
const MAX_SIDE = 1600;

const hasLiveCamera = () => Boolean(navigator.mediaDevices?.getUserMedia);
// On a phone, <input capture> opens the camera app. On a computer it opens the
// file picker, so there it is only offered when the server allows photo files.
const isPhone = () => Boolean(window.matchMedia?.("(pointer: coarse)").matches);

export default function CatchCamera({ allowFiles = false, onPhoto }) {
  const { t } = useTranslation();
  const video = useRef(null);
  const inputId = useId();
  const [camera, setCamera] = useState(() => (hasLiveCamera() ? "starting" : "unavailable"));
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!hasLiveCamera()) return undefined;
    let active = true;
    let stream = null;
    const stop = (source) => source?.getTracks().forEach((track) => track.stop());
    navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: "environment" }, height: { ideal: 1080 }, width: { ideal: 1920 } },
    }).then(async (result) => {
      if (!active) { stop(result); return; }
      stream = result;
      video.current.srcObject = result;
      await video.current.play();
      if (active) setCamera("live");
    }).catch((failure) => {
      stop(stream);
      if (active) setCamera(failure?.name === "NotAllowedError" ? "denied" : "unavailable");
    });
    return () => { active = false; stop(stream); };
  }, [attempt]);

  const retry = () => { setCamera("starting"); setAttempt((value) => value + 1); };

  const shoot = async () => {
    const source = video.current;
    if (!source?.videoWidth) return;
    setBusy(true);
    setError("");
    const scale = Math.min(1, MAX_SIDE / Math.max(source.videoWidth, source.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(source.videoWidth * scale);
    canvas.height = Math.round(source.videoHeight * scale);
    canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => { canvas.toBlob(resolve, "image/jpeg", 0.85); });
    setBusy(false);
    if (!blob) { setError(t("No se pudo tomar la foto. Intenta otra vez.")); return; }
    onPhoto(new File([blob], "captura.jpg", { type: "image/jpeg" }));
  };

  const choose = async (event) => {
    const input = event.currentTarget;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    setError("");
    if (!ACCEPTED_TYPES.includes(file.type)) { setError(t("Usa una imagen JPEG, PNG o WEBP.")); return; }
    setBusy(true);
    const photo = await compressImage(file, { maxDimension: MAX_SIDE, quality: 0.85 });
    setBusy(false);
    if (photo.size > MAX_FILE_SIZE) { setError(t("La foto debe pesar 10 MB o menos.")); return; }
    onPhoto(photo);
  };

  const live = camera === "live";
  const canChoose = allowFiles || (!live && camera !== "starting" && isPhone());
  return <div className="catch-camera">
    <div className={`catch-viewfinder ${live ? "is-live" : ""}`}>
      <video ref={video} muted playsInline aria-label={t("Vista de la cámara")} />
      {live && <span className="catch-reticle" aria-hidden="true" />}
      {!live && <div className="catch-camera-message"><Icon name="camera" size={40} />
        <p role="status">{camera === "starting" ? t("Abriendo la cámara...") : camera === "denied"
          ? t("PawTrack no tiene permiso para usar la cámara. Actívalo en los ajustes del navegador e intenta otra vez.")
          : t("No encontramos una cámara. Abre PawTrack en tu teléfono con una dirección HTTPS.")}</p>
        {camera !== "starting" && hasLiveCamera() && <button className="mini-pixel-button" type="button" onClick={retry}>{t("Reintentar")}</button>}
      </div>}
      {live && <button className="catch-shutter" type="button" disabled={busy} onClick={shoot} aria-label={t("Tomar foto")}><Icon name="paw" size={34} /></button>}
    </div>
    {canChoose && <label className="catch-file" htmlFor={inputId}>
      <Icon name="camera" size={20} /><span>{busy ? t("Preparando foto...") : allowFiles ? t("Elegir una foto (modo de prueba)") : t("Abrir la cámara")}</span>
      <input id={inputId} type="file" accept={ACCEPTED_TYPES.join(",")} capture="environment" disabled={busy} onChange={choose} />
    </label>}
    {error && <p className="form-message error" role="alert">{t(error)}</p>}
  </div>;
}
