import { useState } from "react";
import L from "leaflet";
import { Circle, MapContainer, Marker, TileLayer } from "react-leaflet";
import { useTranslation } from "../i18n/useTranslation";
import { validPosition } from "../utils/nearby";
import Icon from "./Icon";
import "leaflet/dist/leaflet.css";

const pin = L.divIcon({ className: "place-pin", html: '<span aria-hidden="true"></span>', iconAnchor: [11, 11], iconSize: [22, 22] });

// As close as needed to see the circle, but with some streets around it.
const zoneZoom = ({ latitude, zoneRadius }) => Math.min(18, Math.max(12,
  Math.floor(Math.log2(156543 * Math.cos(latitude * Math.PI / 180) * 130 / (2 * Math.max(1, zoneRadius))))));

/** A still map of one place: a pin for the player's own sightings, an area for the rest. */
export default function PlaceMap({ place }) {
  const { t } = useTranslation();
  if (!validPosition(place)) return <p className="place-note">{t("Ubicación no disponible")}</p>;
  const center = [Number(place.latitude), Number(place.longitude)];
  return <figure className="place-map">
    <div role="img" aria-label={place.exact ? t("Mapa del lugar exacto") : t("Mapa de la zona aproximada")}>
      <MapContainer key={center.join()} center={center} zoom={place.exact ? 16 : zoneZoom(place)} className="animal-map" zoomControl={false} dragging={false} scrollWheelZoom={false} doubleClickZoom={false} touchZoom={false} boxZoom={false} keyboard={false}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {place.exact ? <Marker icon={pin} position={center} interactive={false} keyboard={false} /> : <Circle center={center} radius={place.zoneRadius} interactive={false} pathOptions={{ color: "#5b2fd0", fillColor: "#7a4cf0", fillOpacity: 0.25, weight: 3 }} />}
      </MapContainer>
    </div>
    <figcaption>{place.exact ? t("Lugar exacto. Solo tú lo ves.") : t("En algún punto de este círculo.")}</figcaption>
  </figure>;
}

/** Opens the map on request, so a long list does not load dozens of them. */
export function PlaceToggle({ place }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return <div className="place-toggle">
    <button className="mini-pixel-button" type="button" aria-expanded={open} onClick={() => setOpen((value) => !value)}><Icon name="mapPin" size={15} />{open ? t("Ocultar mapa") : t("Ver en el mapa")}</button>
    {open && <PlaceMap place={place} />}
  </div>;
}
