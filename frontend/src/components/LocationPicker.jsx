import React, { useEffect, useRef } from 'react'
import L from 'leaflet'

export default function LocationPicker({ lat, lng, onChange, heightClass = 'h-64' }) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)
  const markerRef = useRef(null)

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return
    const map = L.map(containerRef.current, { center: [lat, lng], zoom: 15 })
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap',
      maxZoom: 19,
    }).addTo(map)

    const pinIcon = L.divIcon({
      className: 'custom-pin',
      html: `<div style="width:20px;height:20px;border-radius:9999px;background:#0b3b5b;border:3px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,0.4)"></div>`,
      iconSize: [20, 20],
      iconAnchor: [10, 10],
    })

    const marker = L.marker([lat, lng], { draggable: true, icon: pinIcon }).addTo(map)
    marker.on('dragend', () => {
      const pos = marker.getLatLng()
      onChange(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)))
    })
    map.on('click', (e) => {
      marker.setLatLng(e.latlng)
      onChange(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)))
    })

    mapRef.current = map
    markerRef.current = marker
    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    if (markerRef.current && mapRef.current) {
      markerRef.current.setLatLng([lat, lng])
    }
  }, [lat, lng])

  return (
    <div className={`overflow-hidden rounded-xl border border-slate-200 ${heightClass}`}>
      <div ref={containerRef} className="h-full w-full" />
    </div>
  )
}
