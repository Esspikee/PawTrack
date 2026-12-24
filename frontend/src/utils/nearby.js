export function validPosition(p) {
  return Boolean(p && p.latitude !== "" && p.longitude !== "" && p.latitude != null && p.longitude != null
    && Number.isFinite(Number(p.latitude)) && Number.isFinite(Number(p.longitude))
    && Math.abs(Number(p.latitude)) <= 90 && Math.abs(Number(p.longitude)) <= 180);
}
export function distanceKm(a, b) {
  if (!validPosition(a) || !validPosition(b)) return null;
  const rad = value => Number(value) * Math.PI / 180;
  const h = Math.sin((rad(b.latitude) - rad(a.latitude)) / 2) ** 2
    + Math.cos(rad(a.latitude)) * Math.cos(rad(b.latitude)) * Math.sin((rad(b.longitude) - rad(a.longitude)) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(Math.min(1, h)));
}
/** How far an animal is, without sounding more precise than the zone it was seen in. */
export function distanceLabel({ distance, exact, zoneRadius = 0 }, t) {
  if (distance == null) return null;
  if (!exact && distance * 1000 <= zoneRadius) return t("En tu zona");
  const step = zoneRadius < 50 ? 10 : 100;
  const meters = Math.max(step, Math.round(distance * 1000 / step) * step);
  if (meters < 1000) return t(exact ? "A {0} m" : "A unos {0} m", { 0: meters });
  return t(exact ? "A {0} km" : "A unos {0} km", { 0: distance.toFixed(1) });
}
export function sortNearby(animals, position) {
  return animals.map(animal => ({ ...animal, distance: distanceKm(position, animal) }))
    .sort((a, b) => (a.distance ?? Infinity) - (b.distance ?? Infinity) || new Date(b.lastSeenAt) - new Date(a.lastSeenAt));
}
