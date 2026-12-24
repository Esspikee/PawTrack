import { useCallback, useEffect, useRef, useState } from "react";

function locationErrorMessage(error) {
  if (error?.reason === "insecure") {
    return "Para usar GPS en iPhone, abre PawTrack con HTTPS o desde localhost.";
  }
  if (error?.code === 1) {
    return "Permiso de ubicación denegado. En iPhone revisa Ajustes > Privacidad y seguridad > Localización > Safari o PawTrack.";
  }
  if (error?.code === 2) return "No fue posible determinar tu ubicación. Intenta moverte a un lugar con mejor señal.";
  if (error?.code === 3) return "La ubicación tardó demasiado. Intenta otra vez.";
  return "La geolocalización no está disponible en este dispositivo.";
}

function isAppleMobileDevice() {
  if (typeof navigator === "undefined") return false;
  const userAgent = navigator.userAgent || "";
  const platform = navigator.platform || "";
  const hasTouch = navigator.maxTouchPoints > 1;
  return /iPad|iPhone|iPod/.test(userAgent) || (platform === "MacIntel" && hasTouch);
}

function isInsecureContext() {
  return typeof window !== "undefined" && window.isSecureContext === false;
}

function canUseGeolocation() {
  if (typeof navigator === "undefined" || !navigator.geolocation) {
    return { ok: false, error: { reason: "unavailable" } };
  }

  return { ok: true, error: null };
}

function getCurrentPosition(options) {
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(resolve, reject, options);
  });
}

function normalizeCoordinates(position) {
  return {
    latitude: position.coords.latitude.toFixed(6),
    longitude: position.coords.longitude.toFixed(6),
  };
}

export function useGeolocation({ auto = true } = {}) {
  const [coordinates, setCoordinates] = useState({ latitude: "", longitude: "" });
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState("");
  const [accuracy, setAccuracy] = useState(null);
  const requestIdRef = useRef(0);
  const mountedRef = useRef(true);
  const isAppleMobile = isAppleMobileDevice();

  // `fresh` is for catches: the reading must say where the player is now.
  const locate = useCallback(async ({ fresh = false } = {}) => {
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    const isActiveRequest = () => mountedRef.current && requestIdRef.current === requestId;
    const support = canUseGeolocation();

    if (!support.ok) {
      setLocationError(locationErrorMessage(support.error));
      return null;
    }

    setLocating(true);
    setLocationError("");

    const balancedOptions = { enableHighAccuracy: false, maximumAge: fresh ? 5000 : 60000, timeout: isAppleMobile ? 9000 : 6000 };
    const preciseOptions = { enableHighAccuracy: true, maximumAge: fresh ? 5000 : 30000, timeout: isAppleMobile ? 20000 : 12000 };
    const attempts = isAppleMobile && !fresh ? [balancedOptions, preciseOptions] : [preciseOptions, balancedOptions];
    let lastError = null;

    try {
      for (const options of attempts) {
        try {
          const position = await getCurrentPosition(options);
          const nextCoordinates = normalizeCoordinates(position);
          const nextAccuracy = position.coords.accuracy ?? null;
          if (isActiveRequest()) {
            setCoordinates(nextCoordinates);
            setAccuracy(nextAccuracy);
          }
          return { ...nextCoordinates, accuracy: nextAccuracy };
        } catch (error) {
          lastError = error;
        }
      }

      if (isActiveRequest()) {
        const failure = isInsecureContext() ? { reason: "insecure" } : lastError;
        setLocationError(locationErrorMessage(failure));
      }
      return null;
    } finally {
      if (isActiveRequest()) {
        setLocating(false);
      }
    }
  }, [isAppleMobile]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      requestIdRef.current += 1;
    };
  }, []);

  useEffect(() => {
    if (!auto) return undefined;
    if (isAppleMobile) {
      return undefined;
    }
    const timer = window.setTimeout(locate, 0);
    return () => window.clearTimeout(timer);
  }, [auto, isAppleMobile, locate]);

  return {
    accuracy,
    coordinates,
    locate,
    locating,
    locationError,
  };
}
