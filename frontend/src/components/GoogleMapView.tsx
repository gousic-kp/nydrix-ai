import React, { useEffect, useRef, useState } from 'react';
import { Crosshair, ExternalLink, MapPin, Minus, Plus } from 'lucide-react';

export interface MapPlaceMarker {
  category: 'PARKING' | 'PETROL' | 'HOSPITAL';
  name: string;
  address: string;
  latitude: number;
  longitude: number;
  distance_meters: number;
  travel_time_seconds?: number | null;
  directions_url?: string;
}

interface GoogleMapViewProps {
  apiKey: string | null;
  latitude: number | null;
  longitude: number | null;
  headingDeg: number | null;
  places: MapPlaceMarker[];
  selectedPlace: MapPlaceMarker | null;
  encodedPolyline?: string | null;
  onSelectPlace?: (place: MapPlaceMarker) => void;
}

const DARK_MAP_STYLE = [
  { elementType: 'geometry', stylers: [{ color: '#111111' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#080808' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#A3A3A3' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#242424' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#3b2412' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#07111a' }] },
];

function decodePolyline(encoded: string): Array<{ lat: number; lng: number }> {
  let index = 0;
  let lat = 0;
  let lng = 0;
  const coords: Array<{ lat: number; lng: number }> = [];
  while (index < encoded.length) {
    let shift = 0;
    let result = 0;
    let b: number;
    do {
      b = encoded.charCodeAt(index++) - 63;
      result |= (b & 0x1f) << shift;
      shift += 5;
    } while (b >= 0x20);
    lat += result & 1 ? ~(result >> 1) : result >> 1;

    shift = 0;
    result = 0;
    do {
      b = encoded.charCodeAt(index++) - 63;
      result |= (b & 0x1f) << shift;
      shift += 5;
    } while (b >= 0x20);
    lng += result & 1 ? ~(result >> 1) : result >> 1;

    coords.push({ lat: lat / 1e5, lng: lng / 1e5 });
  }
  return coords;
}

export const GoogleMapView: React.FC<GoogleMapViewProps> = ({
  apiKey,
  latitude,
  longitude,
  headingDeg,
  places,
  selectedPlace,
  encodedPolyline,
  onSelectPlace,
}) => {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<any>(null);
  const markersRef = useRef<any[]>([]);
  const polylineRef = useRef<any>(null);
  const [scriptLoaded, setScriptLoaded] = useState(false);
  const [mapError, setMapError] = useState('');

  useEffect(() => {
    if (!apiKey) return;
    if ((window as any).google?.maps) {
      setScriptLoaded(true);
      return;
    }

    const existing = document.getElementById('nydrix-gmaps-script');
    if (existing) {
      existing.addEventListener('load', () => setScriptLoaded(true));
      return;
    }

    const script = document.createElement('script');
    script.id = 'nydrix-gmaps-script';
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(apiKey)}&libraries=places`;
    script.async = true;
    script.defer = true;
    script.onload = () => setScriptLoaded(true);
    script.onerror = () => setMapError('Failed to load Google Maps JavaScript API.');
    document.head.appendChild(script);
  }, [apiKey]);

  useEffect(() => {
    if (!scriptLoaded || !mapContainerRef.current || latitude === null || longitude === null) return;
    const gmaps = (window as any).google?.maps;
    if (!gmaps) return;

    if (!mapInstanceRef.current) {
      mapInstanceRef.current = new gmaps.Map(mapContainerRef.current, {
        center: { lat: latitude, lng: longitude },
        zoom: 15,
        styles: DARK_MAP_STYLE,
        disableDefaultUI: true,
      });
    } else {
      mapInstanceRef.current.panTo({ lat: latitude, lng: longitude });
    }

    markersRef.current.forEach((m) => m.setMap(null));
    markersRef.current = [];

    // Vehicle / Current GPS Marker
    const vehicleMarker = new gmaps.Marker({
      position: { lat: latitude, lng: longitude },
      map: mapInstanceRef.current,
      title: 'Current Vehicle Location',
      icon: {
        path: gmaps.SymbolPath.FORWARD_CLOSED_ARROW,
        scale: 6,
        rotation: headingDeg ?? 0,
        fillColor: '#FF6B00',
        fillOpacity: 1,
        strokeColor: '#FFFFFF',
        strokeWeight: 2,
      },
    });
    markersRef.current.push(vehicleMarker);

    // Places Markers (P, F, +)
    places.forEach((pl) => {
      const isSelected =
        selectedPlace &&
        selectedPlace.name === pl.name &&
        selectedPlace.latitude === pl.latitude;

      const labelText = pl.category === 'PARKING' ? 'P' : pl.category === 'PETROL' ? 'F' : '+';
      const fill =
        isSelected
          ? '#FFFFFF'
          : pl.category === 'PARKING'
          ? '#10B981'
          : pl.category === 'PETROL'
          ? '#F59E0B'
          : '#EF4444';

      const marker = new gmaps.Marker({
        position: { lat: pl.latitude, lng: pl.longitude },
        map: mapInstanceRef.current,
        title: `${pl.name} (${Math.round(pl.distance_meters)}m)`,
        label: {
          text: labelText,
          color: isSelected ? '#000000' : '#FFFFFF',
          fontWeight: 'bold',
          fontSize: '11px',
        },
        icon: {
          path: gmaps.SymbolPath.CIRCLE,
          scale: isSelected ? 13 : 10,
          fillColor: fill,
          fillOpacity: 0.95,
          strokeColor: '#FF6B00',
          strokeWeight: isSelected ? 3 : 1.5,
        },
      });
      marker.addListener('click', () => onSelectPlace?.(pl));
      markersRef.current.push(marker);
    });

    if (polylineRef.current) {
      polylineRef.current.setMap(null);
      polylineRef.current = null;
    }

    if (encodedPolyline) {
      polylineRef.current = new gmaps.Polyline({
        path: decodePolyline(encodedPolyline),
        geodesic: true,
        strokeColor: '#FF6B00',
        strokeOpacity: 0.9,
        strokeWeight: 4,
        map: mapInstanceRef.current,
      });
    } else if (selectedPlace) {
      polylineRef.current = new gmaps.Polyline({
        path: [
          { lat: latitude, lng: longitude },
          { lat: selectedPlace.latitude, lng: selectedPlace.longitude },
        ],
        geodesic: true,
        strokeColor: '#38BDF8',
        strokeOpacity: 0.65,
        strokeWeight: 3,
        map: mapInstanceRef.current,
      });
    }
  }, [scriptLoaded, latitude, longitude, headingDeg, places, selectedPlace, encodedPolyline]);

  const zoomBy = (delta: number) => {
    if (!mapInstanceRef.current) return;
    mapInstanceRef.current.setZoom((mapInstanceRef.current.getZoom() || 14) + delta);
  };

  const recenter = () => {
    if (!mapInstanceRef.current || latitude === null || longitude === null) return;
    mapInstanceRef.current.panTo({ lat: latitude, lng: longitude });
    mapInstanceRef.current.setZoom(15);
  };

  if (!apiKey || mapError) {
    return (
      <div className="flex h-80 flex-col items-center justify-center rounded-xl border border-[#292929] bg-[#0b0b0b] p-6 text-center">
        <MapPin className="mb-3 h-9 w-9 text-[#FF6B00]" />
        <div className="text-sm font-semibold text-white">
          {mapError || 'Google Maps API Key Not Configured'}
        </div>
        <p className="mt-1.5 max-w-md text-xs text-[#A3A3A3]">
          Add <code className="text-[#FF8A00]">GOOGLE_MAPS_API_KEY</code> and{' '}
          <code className="text-[#FF8A00]">VITE_GOOGLE_MAPS_API_KEY</code> in <code className="text-white">.env</code>{' '}
          to render live interactive Google Maps, Places, and Routes.
        </p>
        {latitude !== null && longitude !== null ? (
          <div className="mt-4 flex flex-wrap items-center justify-center gap-3 text-xs">
            <span className="rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 font-mono text-white">
              Live GPS: {latitude.toFixed(5)}, {longitude.toFixed(5)}
            </span>
            <a
              href={`https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#FF6B00] px-3 py-1.5 font-semibold text-black hover:bg-[#FF8A00]"
            >
              Open in Google Maps <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        ) : (
          <div className="mt-3 text-xs text-[#A3A3A3]">Waiting for browser GPS coordinates...</div>
        )}
      </div>
    );
  }

  if (latitude === null || longitude === null) {
    return (
      <div className="flex h-80 flex-col items-center justify-center rounded-xl border border-[#292929] bg-[#0b0b0b] p-6 text-center text-xs text-[#A3A3A3]">
        <MapPin className="mb-2 h-8 w-8 text-[#FF6B00]" />
        Enable GPS Location Tracking to center Google Maps on your current position.
      </div>
    );
  }

  return (
    <div className="relative h-80 w-full overflow-hidden rounded-xl border border-[#292929]">
      <div ref={mapContainerRef} className="h-full w-full" />
      <div className="absolute right-3 top-3 flex flex-col gap-1.5">
        <button
          onClick={recenter}
          title="Current Location"
          className="rounded-lg border border-[#292929] bg-[#111111]/90 p-2 text-[#FF8A00] hover:border-[#FF6B00]"
        >
          <Crosshair className="h-4 w-4" />
        </button>
        <button
          onClick={() => zoomBy(1)}
          title="Zoom In"
          className="rounded-lg border border-[#292929] bg-[#111111]/90 p-2 text-white hover:border-[#FF6B00]"
        >
          <Plus className="h-4 w-4" />
        </button>
        <button
          onClick={() => zoomBy(-1)}
          title="Zoom Out"
          className="rounded-lg border border-[#292929] bg-[#111111]/90 p-2 text-white hover:border-[#FF6B00]"
        >
          <Minus className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
};
