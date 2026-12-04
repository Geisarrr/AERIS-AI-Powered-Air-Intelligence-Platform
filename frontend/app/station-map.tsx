"use client";

import { useEffect, useRef, useState } from "react";
import type { Map as LeafletMap, LayerGroup } from "leaflet";
import type { Station } from "./api-client";

export default function StationMap({ stations, selected, onSelect }: {
  stations: Station[]; selected: number | null; onSelect: (id: number) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [basemapFailed, setBasemapFailed] = useState(false);
  const [mapFailed, setMapFailed] = useState(false);
  const [map, setMap] = useState<{ map: LeafletMap; markers: LayerGroup; lib: typeof import("leaflet") }>();
  const select = useRef(onSelect);

  useEffect(() => { select.current = onSelect; }, [onSelect]);

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    let cancelled = false;
    let instance: LeafletMap | undefined;
    import("leaflet").then(lib => {
      if (cancelled) return;
      instance = lib.map(element, { scrollWheelZoom: false, zoomAnimation: false }).setView([-6.2, 106.84], 11);
      const tiles = lib.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(instance);
      tiles.on("tileerror", () => setBasemapFailed(true));
      tiles.on("tileload", () => setBasemapFailed(false));
      setMap({ map: instance, lib, markers: lib.layerGroup().addTo(instance) });
    }).catch(() => { if (!cancelled) setMapFailed(true); });
    return () => { cancelled = true; instance?.remove(); };
  }, []);

  useEffect(() => {
    if (!map) return;
    const { lib, markers } = map;
    markers.clearLayers();
    for (const station of stations) {
      const label = document.createElement("span");
      label.textContent = station.name;
      lib.marker([station.latitude, station.longitude], {
        icon: lib.divIcon({
          className: station.id === selected ? "map-pin active" : "map-pin",
          iconSize: [22, 22],
        }),
        title: station.name,
        alt: station.name,
      }).addTo(markers).bindTooltip(label).on("click", () => select.current(station.id));
    }
  }, [map, selected, stations]);

  useEffect(() => {
    if (!map || !stations.length) return;
    map.map.fitBounds(stations.map(station => [station.latitude, station.longitude]), { padding: [35, 35], maxZoom: 13, animate: false });
  }, [map, stations]);

  return <><div className="map" ref={host} aria-label="Peta stasiun pemantauan" />
    {mapFailed && <p className="notice">Peta belum bisa dimuat. Pilih stasiun dari daftar.</p>}
    {basemapFailed && <p className="notice">Peta dasar belum bisa dimuat. Penanda stasiun tetap tersedia.</p>}</>;
}
