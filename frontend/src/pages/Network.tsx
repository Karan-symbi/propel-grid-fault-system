import { useState, useCallback, useMemo, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Polyline,
  Popup,
  useMap,
} from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import {
  fetchTransformers,
  fetchNetwork,
  type TransformerSummary,
  type PoleData,
  type ConnectionData,
} from '../api/network'

// Helper component to auto-fit map bounds to selected poles & transformer
function MapBoundsFitter({
  poles,
  transformer,
}: {
  poles: PoleData[]
  transformer?: TransformerSummary
}) {
  const map = useMap()

  useEffect(() => {
    if (!poles || poles.length === 0) return

    const points: [number, number][] = poles.map((p) => [p.latitude, p.longitude])
    if (transformer) {
      points.push([transformer.latitude, transformer.longitude])
    }

    const bounds = L.latLngBounds(points)
    map.fitBounds(bounds, { padding: [40, 40], maxZoom: 17 })
  }, [poles, transformer, map])

  return null
}

// =====================================================
// In-map GIS Legend (bottom-left overlay)
// =====================================================

function MapLegend() {
  return (
    <div
      className="absolute bottom-5 left-5 z-[1000] rounded-xl border border-slate-200 bg-white/95 backdrop-blur-sm shadow-md px-4 py-3 text-xs"
      style={{ minWidth: '190px' }}
    >
      <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-2">Legend</p>

      {/* Poles */}
      <div className="space-y-1.5 mb-3">
        <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-wide">Poles</p>

        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full bg-emerald-500 border-2 border-emerald-700 flex-shrink-0" />
          <span className="text-slate-700">Live (energized)</span>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full bg-red-500 border-2 border-red-700 flex-shrink-0" />
          <span className="text-slate-700">Dark (de-energized)</span>
        </div>

        {/* has_device=false — lighter gray ring */}
        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full bg-slate-300 border-2 border-slate-400 flex-shrink-0" />
          <span className="text-slate-700">No monitoring device</span>
        </div>

        {/* Silent / stale — has device but last_seen > 1h */}
        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full bg-slate-400 border-2 border-slate-500 flex-shrink-0" />
          <span className="text-slate-600">Silent (stale &gt;1 h)</span>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full bg-purple-500 border-2 border-purple-700 flex-shrink-0" />
          <span className="text-slate-700">Transformer</span>
        </div>
      </div>

      {/* Connections */}
      <div className="space-y-1.5 border-t border-slate-100 pt-2">
        <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-wide">Connections</p>

        <div className="flex items-center gap-2">
          <span className="inline-block w-6 border-t-[3px] border-blue-500 flex-shrink-0" />
          <span className="text-slate-700">Recorded (live seg.)</span>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-block w-6 border-t-[3px] border-dashed border-amber-500 flex-shrink-0" />
          <span className="text-slate-700">Inferred topology</span>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-block w-6 border-t-[3px] border-red-400 flex-shrink-0" />
          <span className="text-slate-700">Dark segment</span>
        </div>
      </div>
    </div>
  )
}

// =====================================================
// Pole state helpers
// =====================================================

const STALE_THRESHOLD_MS = 60 * 60 * 1000 // 1 hour

function getPoleDisplayState(pole: PoleData, nowMs: number): { fill: string; stroke: string; label: string } {
  if (!pole.has_device) {
    return { fill: '#CBD5E1', stroke: '#94A3B8', label: 'NO DEVICE' }
  }

  // Backend stores naive UTC datetimes, so append 'Z' if missing to parse correctly
  const lastSeenStr = pole.last_seen.endsWith('Z') ? pole.last_seen : `${pole.last_seen}Z`
  const lastSeenMs = new Date(lastSeenStr).getTime()
  const isStale = nowMs - lastSeenMs > STALE_THRESHOLD_MS

  if (isStale) {
    return { fill: '#9CA3AF', stroke: '#6B7280', label: 'SILENT (STALE)' }
  }

  if (!pole.is_energized) {
    return { fill: '#EF4444', stroke: '#DC2626', label: 'DE-ENERGIZED' }
  }

  return { fill: '#10B981', stroke: '#059669', label: 'ENERGIZED' }
}

// =====================================================
// Network Page
// =====================================================

export default function Network() {
  const [selectedId, setSelectedId] = useState<number | null>(null)

  const { data: transformers = [], isLoading: txLoading } = useQuery({
    queryKey: ['transformers'],
    queryFn: fetchTransformers,
  })

  const { data: network, isLoading: netLoading } = useQuery({
    queryKey: ['network', selectedId],
    queryFn: () => fetchNetwork(selectedId!),
    enabled: selectedId !== null,
    refetchInterval: 30_000,
  })

  const handleSelect = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value
    setSelectedId(val ? Number(val) : null)
  }, [])

  const selectedTx = transformers.find((t: TransformerSummary) => t.id === selectedId)

  const poleMap = useMemo(() => {
    const map = new Map<number, PoleData>()
    if (network?.poles) {
      network.poles.forEach((p) => map.set(p.id, p))
    }
    return map
  }, [network?.poles])

  const polylines = useMemo(() => {
    if (!network?.connections || !poleMap.size) return []

    return network.connections
      .map((conn: ConnectionData) => {
        const parent = poleMap.get(conn.parent_pole_id)
        const child = poleMap.get(conn.child_pole_id)

        if (!parent || !child) return null

        // Color the segment based on whether both endpoints are energized
        const isDark = !parent.is_energized || !child.is_energized

        return {
          id: conn.id,
          positions: [
            [parent.latitude, parent.longitude],
            [child.latitude, child.longitude],
          ] as [number, number][],
          inferred: conn.inferred,
          confidence: conn.confidence,
          isDark,
          parentPoleId: parent.pole_id,
          childPoleId: child.pole_id,
        }
      })
      .filter(Boolean)
  }, [network?.connections, poleMap])

  // In a simulated environment, use the latest global event time as "now" 
  // so poles don't all appear instantly stale if the simulator was paused for hours.
  const networkLatestTimeMs = useMemo(() => {
    if (!network?.poles || network.poles.length === 0) return Date.now()
    const maxMs = Math.max(...network.poles.map((p: PoleData) => {
      const str = p.last_seen.endsWith('Z') ? p.last_seen : `${p.last_seen}Z`
      return new Date(str).getTime()
    }))
    return maxMs
  }, [network?.poles])

  const energizedCount = network?.poles.filter((p: PoleData) => p.is_energized).length ?? 0
  const darkCount = (network?.poles.length ?? 0) - energizedCount
  const totalPoles = network?.poles.length ?? 0
  const inferredConns = network?.connections.filter((c: ConnectionData) => c.inferred).length ?? 0

  const initialCenter: [number, number] = selectedTx
    ? [selectedTx.latitude, selectedTx.longitude]
    : [12.95, 77.55]

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-grid-text">Network</h1>
          <p className="mt-1 text-sm text-grid-text-muted">
            Visualize grid topology and pole locations on an interactive map
          </p>
        </div>
        <select
          id="transformer-select"
          value={selectedId ?? ''}
          onChange={handleSelect}
          className="rounded-lg border border-grid-border bg-grid-surface px-4 py-2 text-sm text-grid-text focus:border-grid-accent focus:outline-none card-shadow"
        >
          <option value="">Select transformer…</option>
          {transformers.map((t: TransformerSummary) => (
            <option key={t.id} value={t.id}>
              {t.dt_id} — {t.feeder_id} ({t.topology_source})
            </option>
          ))}
        </select>
      </div>

      {txLoading && (
        <div className="p-6 text-center text-grid-text-muted">Loading transformers…</div>
      )}

      {selectedId !== null && (
        <>
          {/* Transformer info bar */}
          {selectedTx && (
            <div className="flex flex-wrap gap-4 rounded-xl border border-grid-border bg-grid-surface p-4 text-sm card-shadow">
              <div>
                <span className="text-grid-text-muted">DT:</span>{' '}
                <span className="font-semibold text-grid-text">{selectedTx.dt_id}</span>
              </div>
              <div>
                <span className="text-grid-text-muted">Feeder:</span>{' '}
                <span className="text-grid-text">{selectedTx.feeder_id}</span>
              </div>
              <div>
                <span className="text-grid-text-muted">Topology:</span>{' '}
                <span className={selectedTx.topology_source === 'unknown' ? 'text-amber-600 font-medium' : 'text-emerald-600 font-medium'}>
                  {selectedTx.topology_source}
                </span>
              </div>
              <div>
                <span className="text-grid-text-muted">Capacity:</span>{' '}
                <span className="text-grid-text">{selectedTx.capacity_kva} kVA</span>
              </div>
              <div>
                <span className="text-grid-text-muted">Households:</span>{' '}
                <span className="text-grid-text">{selectedTx.households_served}</span>
              </div>
              <div>
                <span className="text-emerald-600 font-semibold">{energizedCount} live</span>
                {darkCount > 0 && (
                  <span className="text-red-600 font-semibold"> · {darkCount} dark</span>
                )}
                <span className="text-grid-text-muted"> / {totalPoles} poles</span>
              </div>
              {inferredConns > 0 && (
                <div>
                  <span className="text-amber-600 font-medium">{inferredConns} inferred connections</span>
                </div>
              )}
            </div>
          )}

          {/* Leaflet Map — Light tile + in-map legend */}
          <div
            className="rounded-xl border border-grid-border bg-grid-surface overflow-hidden relative card-shadow"
            style={{ height: '560px' }}
          >
            {netLoading ? (
              <div className="flex h-full items-center justify-center text-grid-text-muted">
                Loading map & grid network…
              </div>
            ) : (
              <MapContainer
                center={initialCenter}
                zoom={14}
                scrollWheelZoom={true}
                className="h-full w-full z-0"
              >
                {/* Light map tiles (CartoDB Positron) */}
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
                  url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
                />

                {/* Auto-fit map bounds */}
                <MapBoundsFitter poles={network?.poles || []} transformer={selectedTx} />

                {/* Draw connections as polylines */}
                {polylines.map((poly) => poly && (
                  <Polyline
                    key={poly.id}
                    positions={poly.positions}
                    pathOptions={{
                      color: poly.isDark
                        ? '#EF4444'  // dark segment — red
                        : poly.inferred
                        ? '#F59E0B' // inferred — amber
                        : '#3B82F6', // recorded live — blue
                      weight: 3,
                      opacity: 0.85,
                      dashArray: poly.inferred ? '6, 6' : undefined,
                    }}
                  >
                    <Popup>
                      <div className="p-1 space-y-1 font-sans text-xs">
                        <div className="font-bold text-gray-900">Connection #{poly.id}</div>
                        <div><span className="text-gray-500">From:</span> {poly.parentPoleId}</div>
                        <div><span className="text-gray-500">To:</span> {poly.childPoleId}</div>
                        <div>
                          <span className="text-gray-500">Type:</span>{' '}
                          <span className={poly.inferred ? 'text-amber-600 font-semibold' : 'text-blue-600 font-semibold'}>
                            {poly.inferred ? 'Inferred' : 'Recorded'}
                          </span>
                        </div>
                        {poly.isDark && (
                          <div className="text-red-600 font-semibold">⚡ Dark segment</div>
                        )}
                        <div><span className="text-gray-500">Confidence:</span> {(poly.confidence * 100).toFixed(0)}%</div>
                      </div>
                    </Popup>
                  </Polyline>
                ))}

                {/* Plot poles as circle markers */}
                {network?.poles.map((pole: PoleData) => {
                  const { fill, stroke, label } = getPoleDisplayState(pole, networkLatestTimeMs)
                  const radius = !pole.is_energized ? 8 : 6
                  return (
                    <CircleMarker
                      key={pole.id}
                      center={[pole.latitude, pole.longitude]}
                      radius={radius}
                      pathOptions={{
                        fillColor: fill,
                        color: stroke,
                        weight: 2,
                        fillOpacity: 0.9,
                      }}
                    >
                      <Popup>
                        <div className="p-1 space-y-1 font-sans text-xs text-gray-800">
                          <div className="font-bold text-sm text-gray-900">{pole.pole_id}</div>
                          <div className="flex items-center gap-1.5 font-semibold">
                            <span
                              className="inline-block w-2.5 h-2.5 rounded-full"
                              style={{ background: fill }}
                            />
                            <span style={{ color: stroke }}>
                              {label}
                            </span>
                          </div>
                          <div><span className="text-gray-500">Device ID:</span> <span className="font-mono text-gray-900">{pole.device_id || 'None'}</span></div>
                          <div><span className="text-gray-500">Pole Type:</span> {pole.pole_type}</div>
                          <div><span className="text-gray-500">Ward:</span> {pole.ward} {pole.pincode ? `(${pole.pincode})` : ''}</div>
                          <div><span className="text-gray-500">Depth:</span> {pole.depth} | <span className="text-gray-500">Branch:</span> {pole.branch_id ?? 'N/A'}</div>
                          <div>
                            <span className="text-gray-500">Last seen:</span>{' '}
                            {new Date(pole.last_seen.endsWith('Z') ? pole.last_seen : `${pole.last_seen}Z`).toLocaleString()}
                          </div>
                          <div className="text-gray-400 text-[10px] pt-0.5">{pole.latitude.toFixed(6)}, {pole.longitude.toFixed(6)}</div>
                        </div>
                      </Popup>
                    </CircleMarker>
                  )
                })}

                {/* Plot Transformer Location */}
                {selectedTx && (
                  <CircleMarker
                    center={[selectedTx.latitude, selectedTx.longitude]}
                    radius={11}
                    pathOptions={{
                      fillColor: '#A855F7',
                      color: '#7E22CE',
                      weight: 3,
                      fillOpacity: 1.0,
                    }}
                  >
                    <Popup>
                      <div className="p-1 space-y-1 font-sans text-xs text-gray-800">
                        <div className="font-bold text-sm text-purple-900">Transformer {selectedTx.dt_id}</div>
                        <div><span className="text-gray-500">Feeder:</span> {selectedTx.feeder_id}</div>
                        <div><span className="text-gray-500">Topology:</span> <span className="font-semibold">{selectedTx.topology_source.toUpperCase()}</span></div>
                        <div><span className="text-gray-500">Capacity:</span> {selectedTx.capacity_kva} kVA</div>
                        <div><span className="text-gray-500">Households:</span> {selectedTx.households_served}</div>
                        <div className="text-gray-400 text-[10px] pt-0.5">{selectedTx.latitude.toFixed(6)}, {selectedTx.longitude.toFixed(6)}</div>
                      </div>
                    </Popup>
                  </CircleMarker>
                )}

                {/* In-map GIS legend (bottom-left, z-1000 above tiles) */}
                <MapLegend />
              </MapContainer>
            )}
          </div>
        </>
      )}
    </div>
  )
}
