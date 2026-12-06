import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import type { Anchor, MapMode, PositionMessage } from './types';

const TILE_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

// Local (no-GPS) mode uses Leaflet's simple CRS: 1 map unit = 1 metre,
// latlng = [north, east] = [y, x]. No tiles, just a metre grid.
const LOCAL_ZOOM = 2;
const GRID_STEP_M = 20;
const GRID_EXTENT_M = 200;

export class TrackMap {
  private readonly containerId: string;
  private readonly mode: MapMode;
  private map: L.Map | null = null;
  private track: L.Polyline | null = null;
  private startMarker: L.CircleMarker | null = null;
  private currentMarker: L.CircleMarker | null = null;
  private arrow: L.Marker | null = null;
  private grid: L.LayerGroup | null = null;
  private points: L.LatLng[] = [];

  constructor(containerId: string, mode: MapMode = 'gps') {
    this.containerId = containerId;
    this.mode = mode;
  }

  init(anchor: Anchor): void {
    if (!this.map) {
      if (this.mode === 'local') {
        this.map = L.map(this.containerId, {
          crs: L.CRS.Simple,
          zoomControl: true,
          attributionControl: false,
          minZoom: 0,
          maxZoom: 6,
        }).setView([0, 0], LOCAL_ZOOM);
        this.map.getContainer().classList.add('local-map');
        this.drawGrid();
      } else {
        this.map = L.map(this.containerId, { zoomControl: true, attributionControl: true }).setView(
          [anchor.lat, anchor.lon],
          18,
        );
        L.tileLayer(TILE_URL, { maxZoom: 19, attribution: ATTRIBUTION }).addTo(this.map);
      }
    } else if (this.mode === 'gps') {
      this.map.setView([anchor.lat, anchor.lon], 18);
    } else {
      this.map.setView([0, 0], LOCAL_ZOOM);
    }

    this.clearLayers();
    const startLatLng: L.LatLngExpression =
      this.mode === 'local' ? [0, 0] : [anchor.lat, anchor.lon];
    this.startMarker = L.circleMarker(startLatLng, {
      radius: 7,
      color: '#15803d',
      fillColor: '#22c55e',
      fillOpacity: 0.9,
      weight: 2,
    })
      .addTo(this.map)
      .bindPopup('Старт');
    this.track = L.polyline([], { color: '#2563eb', weight: 4, opacity: 0.9 }).addTo(this.map);
    this.currentMarker = L.circleMarker(startLatLng, {
      radius: 9,
      color: '#991b1b',
      fillColor: '#ef4444',
      fillOpacity: 0.95,
      weight: 2,
    }).addTo(this.map);
    this.arrow = L.marker(startLatLng, { icon: this.arrowIcon(0), interactive: false }).addTo(this.map);
  }

  addPosition(position: PositionMessage): void {
    if (!this.map) return;
    const latlng =
      this.mode === 'local'
        ? L.latLng(position.y, position.x)
        : L.latLng(position.lat, position.lon);
    const previous = this.points[this.points.length - 1];
    if (!previous || previous.distanceTo(latlng) > 0.05) {
      this.points.push(latlng);
      this.track?.setLatLngs(this.points);
    }
    this.currentMarker?.setLatLng(latlng);
    this.arrow?.setLatLng(latlng);
    this.arrow?.setIcon(this.arrowIcon(position.heading));

    const bounds = this.map.getBounds();
    if (!bounds.contains(latlng)) {
      this.map.panTo(latlng, { animate: true });
    }
  }

  center(): void {
    if (!this.map) return;
    if (this.mode === 'local') {
      if (this.points.length > 1) {
        const bounds = L.latLngBounds(this.points).pad(0.25);
        this.map.fitBounds(bounds, { maxZoom: 5 });
      } else {
        this.map.setView(this.points[0] ?? [0, 0], LOCAL_ZOOM);
      }
      return;
    }
    const last = this.points[this.points.length - 1];
    if (last) this.map.setView(last, Math.max(this.map.getZoom(), 18));
  }

  reset(): void {
    this.clearLayers();
    this.points = [];
    if (this.map && this.mode === 'gps') this.map.setZoom(18);
    if (this.map && this.mode === 'local') this.map.setView([0, 0], LOCAL_ZOOM);
  }

  destroy(): void {
    if (!this.map) return;
    this.map.getContainer().classList.remove('local-map');
    this.map.remove();
    this.map = null;
    this.grid = null;
    this.track = null;
    this.startMarker = null;
    this.currentMarker = null;
    this.arrow = null;
    this.points = [];
  }

  private drawGrid(): void {
    if (!this.map) return;
    this.grid = L.layerGroup();
    for (let offset = -GRID_EXTENT_M; offset <= GRID_EXTENT_M; offset += GRID_STEP_M) {
      const strong = offset === 0;
      const style = {
        color: strong ? '#334155' : '#1e293b',
        weight: strong ? 1.5 : 1,
        opacity: strong ? 0.9 : 0.7,
        interactive: false,
      };
      L.polyline(
        [
          [-GRID_EXTENT_M, offset],
          [GRID_EXTENT_M, offset],
        ],
        style,
      ).addTo(this.grid);
      L.polyline(
        [
          [offset, -GRID_EXTENT_M],
          [offset, GRID_EXTENT_M],
        ],
        style,
      ).addTo(this.grid);
    }
    this.grid.addTo(this.map);
  }

  private clearLayers(): void {
    for (const layer of [this.track, this.startMarker, this.currentMarker, this.arrow]) {
      layer?.remove();
    }
    this.track = null;
    this.startMarker = null;
    this.currentMarker = null;
    this.arrow = null;
    this.points = [];
  }

  private arrowIcon(heading: number): L.DivIcon {
    const degrees = (heading * 180) / Math.PI;
    return L.divIcon({
      className: 'pdr-arrow-wrap',
      html: `<div class="pdr-arrow" style="transform: rotate(${degrees}deg)">&#9650;</div>`,
      iconSize: [30, 30],
      iconAnchor: [15, 15],
    });
  }
}
