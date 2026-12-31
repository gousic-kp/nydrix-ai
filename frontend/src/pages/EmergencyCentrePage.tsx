import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  Car,
  Compass,
  ExternalLink,
  Fuel,
  Hospital,
  Mail,
  MapPin,
  MessageSquare,
  Navigation,
  ParkingSquare,
  RefreshCw,
  RotateCw,
  ShieldAlert,
  Siren,
  Zap,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { GoogleMapView, MapPlaceMarker } from '../components/GoogleMapView';
import { useApp } from '../context/AppContext';

export const EmergencyCentrePage: React.FC = () => {
  const {
    gpsState,
    startGpsTracking,
    stopGpsTracking,
    refreshGpsLocation,
    liveTelemetry,
    activeEmergency,
    setActiveEmergency,
  } = useApp();

  const [config, setConfig] = useState<any>(null);
  const [emgStatus, setEmgStatus] = useState<any>(null);
  const [history, setHistory] = useState<any>(null);
  const [activeTab, setActiveTab] = useState<'PARKING' | 'PETROL' | 'HOSPITAL'>('PARKING');
  const [placesByCat, setPlacesByCat] = useState<Record<string, any>>({});
  const [selectedPlace, setSelectedPlace] = useState<MapPlaceMarker | null>(null);
  const [routeData, setRouteData] = useState<any>(null);
  const [vehicleMode, setVehicleMode] = useState<'MODE_A_SIMULATED' | 'MODE_B_VEHICLE'>('MODE_A_SIMULATED');
  const [parkingAssistResult, setParkingAssistResult] = useState<any>(null);
  const [hazardFlash, setHazardFlash] = useState(false);
  const [placesError, setPlacesError] = useState('');

  const googleMapsKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY || config?.google_maps_js_key || null;

  const loadEmergencyState = async () => {
    const [cfg, st, hist] = await Promise.all([
      apiRequest('/api/emergency/config-status').catch(() => null),
      apiRequest('/api/emergency/status').catch(() => null),
      apiRequest('/api/emergency/history').catch(() => null),
    ]);
    if (cfg) setConfig(cfg);
    if (st) setEmgStatus(st);
    if (hist) setHistory(hist);
  };

  useEffect(() => {
    loadEmergencyState();
  }, []);

  // Visual hazard flasher loop ONLY when hazard_status is SIMULATED_ACTIVE or ACTIVE
  const hazardStatus = emgStatus?.vehicle_status?.hazard_status || 'VEHICLE_UNAVAILABLE';
  useEffect(() => {
    if (hazardStatus !== 'SIMULATED_ACTIVE' && hazardStatus !== 'ACTIVE') {
      setHazardFlash(false);
      return;
    }
    const id = window.setInterval(() => setHazardFlash((p) => !p), 500);
    return () => window.clearInterval(id);
  }, [hazardStatus]);

  const fetchAllNearbyPlaces = async () => {
    if (gpsState.latitude === null || gpsState.longitude === null) {
      setPlacesError('Start or refresh GPS location first to search nearby places.');
      return;
    }
    setPlacesError('');
    const qs = `lat=${gpsState.latitude}&lng=${gpsState.longitude}`;
    const [p, g, h] = await Promise.all([
      apiRequest(`/api/places/parking?${qs}`).catch((e) => ({ places: [], error: e.message })),
      apiRequest(`/api/places/petrol-stations?${qs}`).catch((e) => ({ places: [], error: e.message })),
      apiRequest(`/api/places/hospitals?${qs}`).catch((e) => ({ places: [], error: e.message })),
    ]);
    setPlacesByCat({ PARKING: p, PETROL: g, HOSPITAL: h });
    const activeErr = p?.error || g?.error || h?.error;
    if (activeErr && !p?.places?.length && !g?.places?.length && !h?.places?.length) {
      setPlacesError(activeErr);
    }
  };

  const selectDestination = async (place: MapPlaceMarker) => {
    setSelectedPlace(place);
    if (gpsState.latitude === null || gpsState.longitude === null) return;
    const rt = await apiRequest('/api/places/route', {
      method: 'POST',
      body: JSON.stringify({
        origin_lat: gpsState.latitude,
        origin_lng: gpsState.longitude,
        dest_lat: place.latitude,
        dest_lng: place.longitude,
      }),
    }).catch(() => null);
    setRouteData(rt);
  };

  const requestHazard = async (requestedState: 'ACTIVE' | 'INACTIVE') => {
    await apiRequest('/api/vehicle/hazard-request', {
      method: 'POST',
      body: JSON.stringify({
        requested_state: requestedState,
        mode: vehicleMode,
        session_id: liveTelemetry.sessionId,
        event_id: emgStatus?.active_emergency?.id ?? null,
      }),
    });
    loadEmergencyState();
  };

  const triggerSafeParkingAssist = async () => {
    const topParking = placesByCat.PARKING?.places?.[0] || selectedPlace;
    const res = await apiRequest('/api/vehicle/parking-assistance', {
      method: 'POST',
      body: JSON.stringify({
        mode: vehicleMode,
        place_name: topParking?.name || null,
        address: topParking?.address || null,
        latitude: topParking?.latitude || null,
        longitude: topParking?.longitude || null,
        session_id: liveTelemetry.sessionId,
        event_id: emgStatus?.active_emergency?.id ?? null,
      }),
    });
    setParkingAssistResult(res);
    loadEmergencyState();
  };

  const triggerManualEmergencyTest = async () => {
    const res = await apiRequest('/api/emergency/trigger', {
      method: 'POST',
      body: JSON.stringify({
        session_id: liveTelemetry.sessionId,
        eye_closure_duration: 10.5,
        trigger_source: 'MANUAL_EMERGENCY_DRILL',
        mode: vehicleMode,
      }),
    });
    setActiveEmergency(res);
    loadEmergencyState();
  };

  const acknowledgeEmergency = async (eventId: number) => {
    await apiRequest('/api/emergency/acknowledge', {
      method: 'POST',
      body: JSON.stringify({ event_id: eventId }),
    });
    setActiveEmergency(null);
    loadEmergencyState();
  };

  const retryNotif = async (notifId: number) => {
    await apiRequest('/api/emergency/notify-contacts', {
      method: 'POST',
      body: JSON.stringify({ retry_notification_id: notifId }),
    });
    loadEmergencyState();
  };

  const allMarkers: MapPlaceMarker[] = [
    ...(placesByCat.PARKING?.places || []),
    ...(placesByCat.PETROL?.places || []),
    ...(placesByCat.HOSPITAL?.places || []),
  ];
  const currentTabList: MapPlaceMarker[] = placesByCat[activeTab]?.places || [];
  const activeEv = emgStatus?.active_emergency;
  const isCritical = activeEv?.response_status === 'ACTIVE' || Boolean(activeEmergency);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Emergency Response & Safe Parking Centre</h1>
          <p className="text-xs text-[#A3A3A3]">
            GPS tracking, Google Maps nearby parking/petrol/hospitals, Smart Hazard Light simulation, and emergency contact dispatch.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={triggerManualEmergencyTest}
            className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/50 bg-red-500/15 px-3.5 py-2 text-xs font-semibold text-red-300 hover:bg-red-500/25"
          >
            <Siren className="h-3.5 w-3.5" /> Test Emergency Workflow
          </button>
          <button
            onClick={loadEmergencyState}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs text-white hover:border-[#FF6B00]"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Sync Status
          </button>
        </div>
      </div>

      {/* Critical Emergency Alert Banner */}
      {isCritical && (
        <div className="rounded-2xl border-2 border-red-500 bg-red-950/85 p-5 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <AlertOctagon className="h-7 w-7 text-red-400 shrink-0" />
              <div>
                <div className="font-display text-base font-bold text-red-100">
                  CRITICAL EMERGENCY: Prolonged eye closure detected. Please stop driving safely.
                </div>
                <div className="text-xs text-red-200">
                  NYDRIX AI EMERGENCY ALERT: Possible driver incapacitation detected. Please stop at a safe location as soon as possible.
                </div>
              </div>
            </div>
            {activeEv?.id && (
              <button
                onClick={() => acknowledgeEmergency(activeEv.id)}
                className="rounded-xl bg-red-500 px-4 py-2 text-xs font-bold text-white hover:bg-red-400"
              >
                Acknowledge Emergency
              </button>
            )}
          </div>
          {activeEv && (
            <div className="flex flex-wrap gap-4 text-[11px] font-mono text-red-200 pt-1">
              <span>Event: {activeEv.event_code}</span>
              <span>Closure: {activeEv.eye_closure_duration}s</span>
              <span>Location: {activeEv.address || 'GPS unavailable'}</span>
            </div>
          )}
        </div>
      )}

      {/* GPS Controls & Telemetry Bar */}
      <div className="glass-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <MapPin className="h-4 w-4 text-[#FF6B00]" />
            <span>GPS Connection:</span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-mono ${
                gpsState.gpsStatus === 'ACTIVE'
                  ? 'bg-emerald-500/15 text-emerald-400'
                  : gpsState.gpsStatus === 'PERMISSION_DENIED' || gpsState.gpsStatus === 'UNAVAILABLE'
                  ? 'bg-red-500/15 text-red-400'
                  : 'bg-[#292929] text-[#A3A3A3]'
              }`}
            >
              {gpsState.gpsStatus}
            </span>
          </div>

          <div className="flex flex-wrap gap-2 text-xs">
            {!gpsState.trackingActive ? (
              <button
                onClick={() => startGpsTracking(liveTelemetry.sessionId)}
                className="rounded-xl bg-[#FF6B00] px-3.5 py-1.5 font-semibold text-black hover:bg-[#FF8A00]"
              >
                Start Location Tracking
              </button>
            ) : (
              <button
                onClick={stopGpsTracking}
                className="rounded-xl border border-red-500/40 bg-red-500/10 px-3.5 py-1.5 font-semibold text-red-300"
              >
                Stop Location Tracking
              </button>
            )}
            <button
              onClick={() => refreshGpsLocation(liveTelemetry.sessionId)}
              className="rounded-xl border border-[#292929] bg-[#111111] px-3.5 py-1.5 hover:border-[#FF6B00]"
            >
              Refresh Location
            </button>
            <button
              onClick={fetchAllNearbyPlaces}
              className="rounded-xl border border-[#FF6B00]/50 bg-[#FF6B00]/10 px-3.5 py-1.5 font-semibold text-[#FF8A00] hover:bg-[#FF6B00]/20"
            >
              Show Nearby Places
            </button>
          </div>
        </div>

        {gpsState.error && (
          <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
            {gpsState.error}
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3">
            <div className="text-[#A3A3A3]">Coordinates (Lat / Lng)</div>
            <div className="mt-1 font-mono text-white">
              {gpsState.latitude !== null && gpsState.longitude !== null
                ? `${gpsState.latitude.toFixed(5)}, ${gpsState.longitude.toFixed(5)}`
                : '--'}
            </div>
          </div>
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3">
            <div className="text-[#A3A3A3]">Accuracy & Heading</div>
            <div className="mt-1 font-mono text-white">
              {gpsState.accuracyMeters != null ? `±${Math.round(gpsState.accuracyMeters)}m` : '--'} ·{' '}
              {gpsState.headingDeg != null ? `${Math.round(gpsState.headingDeg)}°` : 'Heading N/A'}
            </div>
          </div>
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3 sm:col-span-2">
            <div className="text-[#A3A3A3]">Current Location Address</div>
            <div className="mt-1 truncate text-white">{gpsState.address || 'Awaiting GPS fix'}</div>
          </div>
        </div>
      </div>

      {/* Google Map + Nearby Places Side Panel */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="glass-card rounded-2xl p-5 lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span className="font-display text-base font-semibold">Interactive Map & Safe Route Guidance</span>
            {routeData && (
              <span className="font-mono text-[#FF8A00]">
                {routeData.route_available
                  ? `${(routeData.distance_meters / 1000).toFixed(2)} km · ${Math.ceil(
                      (routeData.travel_time_seconds || 60) / 60
                    )} min`
                  : `Straight-line ~${Math.round(routeData.distance_meters || 0)}m`}
              </span>
            )}
          </div>

          <GoogleMapView
            apiKey={googleMapsKey}
            latitude={gpsState.latitude}
            longitude={gpsState.longitude}
            headingDeg={gpsState.headingDeg}
            places={allMarkers}
            selectedPlace={selectedPlace}
            encodedPolyline={routeData?.encoded_polyline}
            onSelectPlace={selectDestination}
          />

          {placesError && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
              {placesError}
            </div>
          )}
        </div>

        {/* Nearby Places List */}
        <div className="glass-card rounded-2xl p-5 flex flex-col">
          <div className="mb-3 flex gap-1.5 rounded-xl bg-[#111111] p-1 text-xs">
            {[
              ['PARKING', 'Parking', ParkingSquare],
              ['PETROL', 'Petrol', Fuel],
              ['HOSPITAL', 'Hospitals', Hospital],
            ].map(([key, label, Icon]: any) => (
              <button
                key={key}
                onClick={() => setActiveTab(key)}
                className={`flex flex-1 items-center justify-center gap-1 rounded-lg py-2 font-medium transition ${
                  activeTab === key ? 'bg-[#FF6B00] text-black' : 'text-[#A3A3A3] hover:text-white'
                }`}
              >
                <Icon className="h-3.5 w-3.5" /> {label}
              </button>
            ))}
          </div>

          <div className="flex-1 space-y-2.5 max-h-72 overflow-y-auto pr-1 text-xs">
            {!currentTabList.length ? (
              <div className="rounded-xl border border-dashed border-[#292929] p-6 text-center text-[#A3A3A3]">
                {placesByCat[activeTab]?.error || 'Click "Show Nearby Places" after acquiring GPS location.'}
              </div>
            ) : (
              currentTabList.map((pl: any, idx: number) => (
                <div
                  key={`${pl.name}-${idx}`}
                  className={`rounded-xl border p-3 transition ${
                    selectedPlace?.name === pl.name
                      ? 'border-[#FF6B00] bg-[#FF6B00]/10'
                      : 'border-[#292929] bg-[#111111]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-semibold text-white">{pl.name}</div>
                    <span className="shrink-0 font-mono text-[#FF8A00]">
                      {(pl.distance_meters / 1000).toFixed(2)} km
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-[#A3A3A3]">{pl.address}</div>
                  <div className="mt-1 flex flex-wrap gap-2 text-[10px] text-[#A3A3A3]">
                    {pl.travel_time_seconds && <span>~{Math.ceil(pl.travel_time_seconds / 60)} min drive</span>}
                    {pl.opening_hours && <span>· {pl.opening_hours}</span>}
                    {pl.phone_number && <span>· {pl.phone_number}</span>}
                  </div>
                  {pl.availability_info && (
                    <div className="mt-1 text-[10px] text-amber-300">{pl.availability_info}</div>
                  )}
                  <div className="mt-2.5 flex gap-2">
                    <button
                      onClick={() => selectDestination(pl)}
                      className="inline-flex items-center gap-1 rounded-lg border border-[#292929] px-2.5 py-1 text-[11px] hover:border-[#FF6B00]"
                    >
                      <Navigation className="h-3 w-3 text-[#FF6B00]" /> View Route
                    </button>
                    {pl.directions_url && (
                      <a
                        href={pl.directions_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg bg-[#FF6B00] px-2.5 py-1 text-[11px] font-semibold text-black hover:bg-[#FF8A00]"
                      >
                        Directions <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Automated Safe Parking Assistance + Smart Hazard Lights + Contacts Status */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Safe Parking Assistance */}
        <div className="glass-card rounded-2xl p-5 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 font-display text-sm font-semibold">
              <Car className="h-4 w-4 text-[#FF6B00]" /> Automated Safe Parking Assistance
            </span>
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => setVehicleMode('MODE_A_SIMULATED')}
              className={`flex-1 rounded-lg border py-1.5 text-[11px] font-medium ${
                vehicleMode === 'MODE_A_SIMULATED'
                  ? 'border-[#FF6B00] bg-[#FF6B00]/15 text-[#FF8A00]'
                  : 'border-[#292929] bg-[#111111] text-[#A3A3A3]'
              }`}
            >
              Mode A: Web Demo (Simulated)
            </button>
            <button
              onClick={() => setVehicleMode('MODE_B_VEHICLE')}
              className={`flex-1 rounded-lg border py-1.5 text-[11px] font-medium ${
                vehicleMode === 'MODE_B_VEHICLE'
                  ? 'border-[#FF6B00] bg-[#FF6B00]/15 text-[#FF8A00]'
                  : 'border-[#292929] bg-[#111111] text-[#A3A3A3]'
              }`}
            >
              Mode B: Real Vehicle API
            </button>
          </div>

          <button
            onClick={triggerSafeParkingAssist}
            className="w-full rounded-xl bg-[#FF6B00] py-2 font-semibold text-black hover:bg-[#FF8A00]"
          >
            Activate Safe Parking Assistance
          </button>

          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3 space-y-1.5">
            <div className="text-[#A3A3A3]">
              Vehicle Connection:{' '}
              <strong className="text-white">
                {emgStatus?.vehicle_status?.vehicle_connected ? 'CONNECTED' : 'UNAVAILABLE'}
              </strong>
            </div>
            <div className="text-[#A3A3A3]">
              Parking Assist Status:{' '}
              <strong className="text-[#FF8A00]">
                {parkingAssistResult?.status || emgStatus?.vehicle_status?.parking_assist_status || 'STANDBY'}
              </strong>
            </div>
            {parkingAssistResult?.message && (
              <p className="text-[11px] text-amber-300">{parkingAssistResult.message}</p>
            )}
          </div>
        </div>

        {/* Smart Hazard Light Activation */}
        <div className="glass-card rounded-2xl p-5 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 font-display text-sm font-semibold">
              <Zap className="h-4 w-4 text-[#FF6B00]" /> Smart Hazard Light Activation
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] ${
                hazardStatus === 'SIMULATED_ACTIVE'
                  ? 'bg-amber-500/20 text-amber-300'
                  : hazardStatus === 'ACTIVE'
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : 'bg-[#292929] text-[#A3A3A3]'
              }`}
            >
              {hazardStatus}
            </span>
          </div>

          <div
            className={`flex items-center justify-center rounded-xl border py-5 transition ${
              hazardFlash
                ? 'border-[#FF6B00] bg-[#FF6B00]/30 text-[#FF8A00]'
                : 'border-[#292929] bg-[#111111] text-[#A3A3A3]'
            }`}
          >
            <div className="flex items-center gap-3 font-mono text-sm font-bold">
              <span>◀ HAZARD</span>
              <Compass className="h-5 w-5" />
              <span>HAZARD ▶</span>
            </div>
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => requestHazard('ACTIVE')}
              className="flex-1 rounded-xl border border-[#FF6B00]/50 bg-[#FF6B00]/15 py-2 font-semibold text-[#FF8A00] hover:bg-[#FF6B00]/25"
            >
              Request Hazard ON
            </button>
            <button
              onClick={() => requestHazard('INACTIVE')}
              className="flex-1 rounded-xl border border-[#292929] bg-[#111111] py-2 text-[#A3A3A3] hover:text-white"
            >
              Hazard OFF
            </button>
          </div>
          <div className="text-[11px] text-[#A3A3A3]">
            Never reports real vehicle hazard activation unless connected & confirmed by an authorized vehicle interface.
          </div>
        </div>

        {/* Emergency Contact SMS & Email Status */}
        <div className="glass-card rounded-2xl p-5 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 font-display text-sm font-semibold">
              <ShieldAlert className="h-4 w-4 text-[#FF6B00]" /> Emergency Notifications
            </span>
            <Link to="/settings" className="text-[#FF8A00] hover:underline">
              Manage Contacts
            </Link>
          </div>

          {!emgStatus?.notifications?.length ? (
            <div className="rounded-xl border border-dashed border-[#292929] p-4 text-[#A3A3A3]">
              No SMS or Email dispatches recorded for the latest event. Add consented emergency contacts in Settings.
            </div>
          ) : (
            <div className="space-y-2 max-h-44 overflow-y-auto pr-1">
              {emgStatus.notifications.map((n: any) => (
                <div key={n.id} className="rounded-xl border border-[#292929] bg-[#111111] p-3">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 font-semibold text-white">
                      {n.channel === 'SMS' ? (
                        <MessageSquare className="h-3.5 w-3.5 text-sky-400" />
                      ) : (
                        <Mail className="h-3.5 w-3.5 text-[#FF8A00]" />
                      )}
                      {n.channel}: {n.recipient}
                    </span>
                    <span
                      className={`font-mono text-[10px] ${
                        n.delivery_status === 'SENT'
                          ? 'text-emerald-400'
                          : n.delivery_status === 'NOT_CONFIGURED'
                          ? 'text-amber-300'
                          : 'text-red-400'
                      }`}
                    >
                      {n.delivery_status}
                    </span>
                  </div>
                  <div className="mt-1 text-[10px] text-[#A3A3A3]">{n.provider_response}</div>
                  {n.delivery_status !== 'SENT' && (
                    <button
                      onClick={() => retryNotif(n.id)}
                      className="mt-1.5 inline-flex items-center gap-1 rounded border border-[#292929] px-2 py-0.5 text-[10px] hover:border-[#FF6B00]"
                    >
                      <RotateCw className="h-2.5 w-2.5" /> Retry ({n.retry_count}/3)
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Emergency Event History */}
      <div className="glass-card rounded-2xl p-5 space-y-3">
        <h2 className="font-display text-base font-semibold">Emergency Response History</h2>
        {!history?.events?.length ? (
          <p className="text-xs text-[#A3A3A3]">No critical emergency response events recorded.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#292929] text-[#A3A3A3]">
                <tr>
                  <th className="py-2 pr-4">Event</th>
                  <th className="py-2 pr-4">Trigger</th>
                  <th className="py-2 pr-4">Location</th>
                  <th className="py-2 pr-4">Parking / Hospital</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#292929]">
                {history.events.slice(0, 10).map((e: any) => (
                  <tr key={e.id}>
                    <td className="py-2.5 pr-4 font-mono text-[#FF8A00]">{e.event_code}</td>
                    <td className="py-2.5 pr-4">
                      {e.trigger_source} ({e.eye_closure_duration}s)
                    </td>
                    <td className="py-2.5 pr-4 text-[#A3A3A3]">{e.address || 'GPS unavailable'}</td>
                    <td className="py-2.5 pr-4 text-[#A3A3A3]">
                      {e.recommended_parking_name || '--'} / {e.recommended_hospital_name || '--'}
                    </td>
                    <td className="py-2.5 pr-4 font-mono">{e.response_status}</td>
                    <td className="py-2.5 text-right text-[#A3A3A3]">
                      {new Date(e.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
