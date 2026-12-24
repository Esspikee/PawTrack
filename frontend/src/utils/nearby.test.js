import { describe, expect, it } from "vitest";
import { translate } from "../i18n/translate";
import { distanceKm, distanceLabel, sortNearby, validPosition } from "./nearby";

describe("nearby discovery", () => {
  it("does not treat missing coordinates as the equator", () => {
    for (const latitude of ["", null, undefined, NaN, 91]) expect(validPosition({ latitude, longitude: 0 })).toBe(false);
    expect(validPosition({ latitude: 0, longitude: 0 })).toBe(true);
    expect(distanceKm({ latitude: "", longitude: "" }, { latitude: 0, longitude: 0 })).toBeNull();
  });
  it("calculates geographic distance and sorts closest first", () => {
    const position = { latitude: 0, longitude: 0 };
    const animals = [{ id: "far", latitude: 1, longitude: 0 }, { id: "near", latitude: 0, longitude: .01 }];
    expect(distanceKm(position, animals[0])).toBeCloseTo(111.195, 2);
    expect(sortNearby(animals, position).map(a => a.id)).toEqual(["near", "far"]);
    expect(distanceLabel({ distance: .25, exact: true }, (text, values) => translate("es", text, values))).toBe("A 250 m");
    expect(distanceLabel({ distance: 1.26, exact: true }, (text, values) => translate("en", text, values))).toBe("1.3 km away");
    expect(distanceLabel({ distance: null })).toBeNull();
    const zone = (zoneRadius) => (distance) => distanceLabel({ distance, exact: false, zoneRadius }, (text, values) => translate("es", text, values));
    expect([.004, .012, .433, .997, 1.26].map(zone(5))).toEqual(["En tu zona", "A unos 10 m", "A unos 430 m", "A unos 1.0 km", "A unos 1.3 km"]);
    expect([.09, .433].map(zone(100))).toEqual(["En tu zona", "A unos 400 m"]);
  });
  it("falls back to recent sightings without location permission", () => {
    const animals = [{ id: "old", lastSeenAt: "2026-01-01" }, { id: "new", lastSeenAt: "2026-10-01" }];
    expect(sortNearby(animals, {}).map(a => a.id)).toEqual(["new", "old"]);
  });
});
