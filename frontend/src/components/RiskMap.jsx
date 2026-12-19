import React, { useEffect, useRef } from 'react'
import L from 'leaflet'
import { RISK_COLORS, TYPE_LABELS } from '../lib/api'

export default function RiskMap({
  assets = [],
  hotspots = [],
  showHeatmap = false,
  showHotspots = true,
  heightClass = 'h-[520px]',
  center = [12.9716, 77.6412],
  zoom = 14,
  onSelectAsset,
  selectedAssetId = null,
}) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)
  const layerGroupRef = useRef(null)
  const heatLayerRef = useRef(null)
  const hotspotLayerRef = useRef(null)

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return
    const map = L.map(containerRef.current, {
      center,
      zoom,
      zoomControl: true,
    })

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    layerGroupRef.current = L.layerGroup().addTo(map)
    heatLayerRef.current = L.layerGroup().addTo(map)
    hotspotLayerRef.current = L.layerGroup().addTo(map)
    mapRef.current = map

    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const markers = layerGroupRef.current
    const heat = heatLayerRef.current
    const clusters = hotspotLayerRef.current

    markers.clearLayers()
    heat.clearLayers()
    clusters.clearLayers()

    // Lightweight translucent radial heatmap circles (zero external CDN plugin dependency)
    if (showHeatmap) {
      assets.forEach((a) => {
        if (a.score < 28) return
        const color = RISK_COLORS[a.risk_level] || '#eab308'
        const radius = 90 + (a.score / 100) * 180
        L.circle([a.lat, a.lng], {
          radius,
          stroke: false,
          fillColor: color,
          fillOpacity: 0.14 + (a.score / 100) * 0.16,
          interactive: false,
        }).addTo(heat)
      })
    }

    // DBSCAN Spatial Hotspot cluster rings
    if (showHotspots && hotspots?.length) {
      hotspots.forEach((h) => {
        L.circle([h.center_lat, h.center_lng], {
          radius: h.radius_m || 180,
          color: '#dc2626',
          weight: 2,
          dashArray: '6 5',
          fillColor: '#ef4444',
          fillOpacity: 0.08,
        })
          .bindTooltip(
            `<div style="font-size:11px;line-height:1.3"><strong>${h.label}</strong> (${h.dominant_type})<br/>${h.asset_count} assets · ${h.complaints_180d} complaints/6m</div>`,
            { sticky: true }
          )
          .addTo(clusters)
      })
    }

    // Asset markers colored by risk level
    assets.forEach((a) => {
      const color = RISK_COLORS[a.risk_level] || '#16a34a'
      const isSelected = selectedAssetId && selectedAssetId === a.id
      const size = a.risk_level === 'critical' ? 18 : a.risk_level === 'high' ? 15 : 12
      const ring = isSelected ? 'box-shadow:0 0 0 4px rgba(11,59,91,0.45);transform:scale(1.2);' : ''
      const pulse = a.risk_level === 'critical' && !isSelected ? 'civic-marker-pulse' : ''

      const icon = L.divIcon({
        className: 'custom-civic-icon',
        html: `<div class="${pulse}" style="width:${size}px;height:${size}px;border-radius:9999px;background:${color};border:2.5px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35);transition:all 0.2s;${ring}"></div>`,
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
      })

      const marker = L.marker([a.lat, a.lng], { icon })
      marker.bindTooltip(
        `<div style="font-size:12px">
          <div style="font-weight:700;color:#0f172a">#${a.asset_code} · ${TYPE_LABELS[a.asset_type] || a.asset_type}</div>
          <div style="color:#475569">${a.ward_code || ''} — Risk <strong>${Math.round(a.score)}/100</strong> (${a.risk_level})</div>
          <div style="color:#0b3b5b;font-weight:600;text-transform:capitalize">Action: ${a.recommendation}</div>
        </div>`,
        { direction: 'top', offset: [0, -8] }
      )
      marker.on('click', () => {
        if (onSelectAsset) onSelectAsset(a)
      })
      marker.addTo(markers)
    })
  }, [assets, hotspots, showHeatmap, showHotspots, selectedAssetId])

  return (
    <div className={`relative w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 ${heightClass}`}>
      <div ref={containerRef} className="h-full w-full" />
      <div className="pointer-events-none absolute bottom-3 left-3 z-[400] flex flex-wrap items-center gap-2 rounded-lg bg-white/95 px-3 py-1.5 text-[11px] font-medium text-slate-700 shadow-sm backdrop-blur border border-slate-200">
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-red-600" />Critical (80+)</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-orange-500" />High (60–79)</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-amber-400" />Moderate (35–59)</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />Low (&lt;35)</span>
      </div>
    </div>
  )
}
