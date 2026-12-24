import { translate } from "../i18n/translate";
import { BREEDS } from "../data/breeds";
import { LEVELS, nextLevelXp } from "../data/levels";
import { assetUrl } from "../services/api";

const timezonePattern = /(Z|[+-]\d{2}:?\d{2})$/;

export function animalTitle(animal) {
  const customName = (animal?.nombre ?? animal?.customName ?? "").trim();
  if (customName) return customName;

  const species = animal?.especie ?? animal?.species ?? "Animal";
  const color = animal?.color_principal ?? animal?.color ?? "Sin color";
  return `${species} · ${color}`;
}

export function formatRelativeTime(value, locale = "es") {
  if (!value) return translate(locale, "Sin fecha");
  const timestamp = parseBackendDate(value).getTime();
  if (Number.isNaN(timestamp)) return translate(locale, "Sin fecha");

  const seconds = Math.round((timestamp - Date.now()) / 1000);
  const formatter = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  const ranges = [
    [31536000, "year"],
    [2592000, "month"],
    [604800, "week"],
    [86400, "day"],
    [3600, "hour"],
    [60, "minute"],
  ];

  for (const [amount, unit] of ranges) {
    if (Math.abs(seconds) >= amount) {
      return formatter.format(Math.round(seconds / amount), unit);
    }
  }

  return formatter.format(seconds, "second");
}

export function formatDateTime(value, locale = "es") {
  if (!value) return { date: translate(locale, "Sin fecha"), time: "" };
  const date = parseBackendDate(value);
  if (Number.isNaN(date.getTime())) return { date: translate(locale, "Sin fecha"), time: "" };

  return {
    date: new Intl.DateTimeFormat(locale === "en" ? "en-US" : "es-CO", { dateStyle: "medium" }).format(date),
    time: new Intl.DateTimeFormat(locale === "en" ? "en-US" : "es-CO", { hour: "2-digit", minute: "2-digit" }).format(date),
  };
}

export function parseBackendDate(value) {
  if (value instanceof Date) return value;
  if (typeof value !== "string") return new Date(value);

  const normalized = value.includes("T") && !timezonePattern.test(value)
    ? `${value}Z`
    : value;
  return new Date(normalized);
}

export function mapSighting(raw) {
  const formatted = formatDateTime(raw.fecha_creacion);
  return {
    id: raw.id_avistamiento,
    animalId: raw.id_animal,
    isMine: raw.es_mio === true,
    confirmedByMe: raw.confirmado_por_mi === true,
    latitude: Number(raw.latitud),
    longitude: Number(raw.longitud),
    exact: raw.ubicacion_aproximada === false,
    zoneRadius: raw.radio_zona_m ?? 0,
    description: raw.descripcion || "",
    photoPath: raw.foto_url,
    photoUrl: assetUrl(raw.foto_url),
    createdAt: raw.fecha_creacion,
    date: formatted.date,
    time: formatted.time,
    confirmations: raw.cantidad_confirmaciones ?? 0,
    raw,
  };
}

export function mapAnimal(raw) {
  const history = (raw.avistamientos ?? [])
    .map(mapSighting)
    .sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
  const latest = history[0];
  const species = raw.especie;
  const color = raw.color_principal;

  return {
    id: raw.id_animal,
    name: animalTitle(raw),
    customName: raw.nombre ?? "",
    species,
    breedId: raw.raza ?? null,
    breed: BREEDS.find((breed) => breed.id === raw.raza)?.displayName ?? "",
    color,
    avatar: species === "Gato" ? "cat" : "husky",
    photoPath: raw.foto_principal,
    photoUrl: assetUrl(raw.foto_principal),
    sightings: raw.total_avistamientos ?? history.length,
    confirmations: raw.cantidad_confirmaciones ?? 0,
    latitude: Number(raw.ultima_latitud),
    longitude: Number(raw.ultima_longitud),
    exact: raw.ubicacion_aproximada === false,
    zoneRadius: raw.radio_zona_m ?? 0,
    isDiscoverer: raw.es_descubridor === true,
    lastSeenAgo: formatRelativeTime(raw.fecha_ultimo_avistamiento),
    lastSeenAt: raw.fecha_ultimo_avistamiento,
    description: latest?.description || "",
    firstSeenAt: raw.fecha_primer_avistamiento,
    history,
    raw,
  };
}

export function mapAchievement(raw) {
  const goal = raw.objetivo ?? 1;
  const progress = Math.max(0, Math.min(goal, raw.progreso ?? 0));
  const reward = raw.patitas ?? raw.puntos ?? 0;

  return {
    id: raw.clave,
    icon: raw.icono || "trophy",
    label: raw.titulo,
    detail: raw.descripcion,
    points: reward,
    pawPrintReward: reward,
    goal,
    current: progress,
    progress: goal > 0 ? Math.min(100, (progress / goal) * 100) : 100,
    completed: Boolean(raw.completado),
    category: raw.categoria ?? "general",
    categoryLabel: raw.categoria_titulo ?? "General",
    rarity: raw.rareza ?? "common",
    rarityLabel: raw.rareza_titulo ?? "Común",
    hidden: Boolean(raw.oculto),
    unlockedAt: raw.fecha_desbloqueo ?? null,
    value: `${progress}/${goal}`,
    raw,
  };
}

export function mapAchievementsResponse(raw) {
  return {
    achievementPoints: raw?.patitas ?? raw?.puntos_logros ?? 0,
    achievements: (raw?.logros ?? []).map(mapAchievement),
    categories: raw?.categorias ?? [],
    rarities: raw?.rarezas ?? [],
  };
}

export function mapActivity(raw) {
  return {
    type: raw.tipo,
    date: raw.fecha,
    animal: raw.animal ? mapAnimal(raw.animal) : null,
    xp: raw.xp ?? 0,
    achievement: raw.tipo === "logro" ? mapAchievement({ ...raw, completado: true }) : null,
  };
}

export function mapCatch(raw) {
  return {
    animal: mapAnimal(raw.animal),
    sighting: mapSighting(raw.avistamiento),
    isNewAnimal: raw.es_animal_nuevo,
    isNewBreed: raw.raza_nueva,
    isRare: raw.raza_rara,
    xp: raw.xp_ganado,
    points: raw.puntos_totales,
    level: raw.nivel_actual,
    leveledUp: raw.subio_nivel,
    achievements: (raw.logros_nuevos ?? []).map(mapAchievement),
  };
}

export function mapUser(raw) {
  if (!raw) return null;
  const level = raw.nivel_actual ?? 1;
  const points = raw.puntos_totales ?? 0;
  const floor = LEVELS[level - 1]?.xp ?? 0;
  const next = nextLevelXp(level);
  const progress = next ? Math.max(0, Math.min(100, ((points - floor) / (next - floor)) * 100)) : 100;

  return {
    id: raw.id_usuario,
    username: raw.username,
    email: raw.email,
    isAdmin: raw.is_admin === true,
    points,
    achievementPoints: raw.patitas ?? raw.puntos_logros ?? 0,
    avatar: raw.avatar ?? null,
    frame: raw.marco ?? null,
    level,
    rank: LEVELS[level - 1]?.title ?? "Explorador",
    xpProgress: progress,
    xpLabel: next ? `${points} / ${next} pts` : `${points} pts`,
    animalsDiscovered: raw.animales_descubiertos ?? 0,
    sightings: raw.avistamientos_realizados ?? 0,
    confirmations: raw.confirmaciones_realizadas ?? 0,
    raw,
  };
}
