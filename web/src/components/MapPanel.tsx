import { MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet';
import L from 'leaflet';
import type { LatLngExpression } from 'leaflet';
import 'leaflet/dist/leaflet.css';
import type { Attendance, Placement } from '../types';
import { Icon } from './Icon';

const pin = new L.Icon({ iconUrl: 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="32" height="42" viewBox="0 0 32 42"%3E%3Cpath fill="%230f766e" stroke="white" stroke-width="2" d="M16 1C8 1 2 7 2 15c0 10 14 25 14 25s14-15 14-25C30 7 24 1 16 1z"/%3E%3Ccircle fill="white" cx="16" cy="15" r="5"/%3E%3C/svg%3E', iconSize: [32, 42], iconAnchor: [16, 42] });
function Recenter({ point }: { point: LatLngExpression }) { const map = useMap(); return <button className="map-control" onClick={() => map.setView(point, 13)}><Icon name="map" /></button>; }
function valid(latitude: number | null | undefined, longitude: number | null | undefined) { return typeof latitude === 'number' && typeof longitude === 'number' && Number.isFinite(latitude) && Number.isFinite(longitude) && latitude >= -90 && latitude <= 90 && longitude >= -180 && longitude <= 180; }
type MapPoint = { point: LatLngExpression; label: string; sub: string };

export function PlacementMap({ placements = [], attendance = [], height = 360 }: { placements?: Placement[]; attendance?: Attendance[]; height?: number }) {
  const points: MapPoint[] = placements.flatMap(p => valid(p.location?.latitude, p.location?.longitude) ? [{ point: [p.location!.latitude, p.location!.longitude] as LatLngExpression, label: p.organizationName || p.organization?.name || p.title, sub: p.title }] : []);
  const attendancePoints: MapPoint[] = attendance.flatMap(item => {
    const identity = `${item.studentName || 'Student'} · ${item.studentRegistrationNumber || 'Admission number unavailable'}`;
    const locations: MapPoint[] = [];
    if (valid(item.checkInLatitude, item.checkInLongitude)) locations.push({ point: [item.checkInLatitude!, item.checkInLongitude!] as LatLngExpression, label: identity, sub: `Check-in · ${item.attendanceDate} · ${item.checkInAccuracyMeters ?? '—'}m accuracy` });
    if (valid(item.checkOutLatitude, item.checkOutLongitude)) locations.push({ point: [item.checkOutLatitude!, item.checkOutLongitude!] as LatLngExpression, label: identity, sub: `Check-out · ${item.attendanceDate} · ${item.checkOutAccuracyMeters ?? '—'}m accuracy` });
    return locations;
  });
  const all = [...points, ...attendancePoints];
  const center = all[0]?.point;
  if (!center) return <div className="map-wrap" style={{ height }}><div className="map-empty"><Icon name="map" size={25} /><span>No valid coordinates returned by the API</span></div></div>;
  return <div className="map-wrap" style={{ height }}><MapContainer center={center} zoom={all.length ? 10 : 11} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}><TileLayer attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />{points.map((item, i) => <Marker key={`p-${i}`} position={item.point} icon={pin}><Popup><strong>{item.label}</strong><br />{item.sub}</Popup></Marker>)}{attendancePoints.map((item, i) => <Marker key={`a-${i}`} position={item.point} icon={pin}><Popup><strong>{item.label}</strong><br />{item.sub}</Popup></Marker>)}<Recenter point={center} /></MapContainer></div>;
}
