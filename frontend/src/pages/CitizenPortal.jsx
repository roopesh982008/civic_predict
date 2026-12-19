import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Crosshair,
  MapPin,
  Sparkles,
  ThumbsUp,
} from 'lucide-react'
import Layout from '../components/Layout'
import LocationPicker from '../components/LocationPicker'
import { StatusBadge, TypeBadge } from '../components/RiskBadge'
import StatusTimeline from '../components/StatusTimeline'
import { apiRequest, formatDateTime } from '../lib/api'

export default function CitizenPortal() {
  const [tab, setTab] = useState('report')
  const [category, setCategory] = useState('pothole')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [severity, setSeverity] = useState(3)
  const [lat, setLat] = useState(12.9727)
  const [lng, setLng] = useState(77.6405)
  const [photo, setPhoto] = useState(null)
  const [photoPreview, setPhotoPreview] = useState(null)

  const [nearbyCheck, setNearbyCheck] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [submitResult, setSubmitResult] = useState(null)
  const [error, setError] = useState('')

  const [myComplaints, setMyComplaints] = useState([])
  const [nearbyIssues, setNearbyIssues] = useState([])

  // Live 28m duplicate detection whenever pin or category moves
  useEffect(() => {
    const timer = setTimeout(() => {
      apiRequest(`/api/complaints/nearby-check?lat=${lat}&lng=${lng}&category=${category}`)
        .then(setNearbyCheck)
        .catch(() => {})
    }, 350)
    return () => clearTimeout(timer)
  }, [lat, lng, category])

  const loadMyComplaints = () => {
    apiRequest('/api/complaints?mine=true&limit=50')
      .then((res) => setMyComplaints(res.items || []))
      .catch(() => {})
  }

  const loadNearby = () => {
    apiRequest(`/api/complaints/nearby?lat=${lat}&lng=${lng}&radius_m=1500&limit=30`)
      .then((res) => setNearbyIssues(res.items || []))
      .catch(() => {})
  }

  useEffect(() => {
    loadMyComplaints()
    loadNearby()
  }, [tab])

  const useGps = () => {
    if (!navigator.geolocation) return
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(6)))
        setLng(Number(pos.coords.longitude.toFixed(6)))
      },
      () => {
        setError('GPS access denied — drag the map pin manually.')
      }
    )
  }

  const handlePhotoChange = (e) => {
    const f = e.target.files?.[0]
    if (!f) return
    setPhoto(f)
    setPhotoPreview(URL.createObjectURL(f))
  }

  const handleUpvote = async (complaintId) => {
    try {
      const res = await apiRequest(`/api/complaints/${complaintId}/upvote`, { method: 'POST' })
      setNearbyCheck((prev) =>
        prev
          ? {
              ...prev,
              duplicates: prev.duplicates.map((d) =>
                d.id === complaintId ? { ...d, upvotes: res.upvotes } : d
              ),
            }
          : prev
      )
      setNearbyIssues((prev) =>
        prev.map((d) => (d.id === complaintId ? { ...d, upvotes: res.upvotes } : d))
      )
    } catch (err) {
      setError(err.message)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitResult(null)
    setSubmitting(true)
    try {
      const fd = new FormData()
      fd.append('category', category)
      fd.append('title', title)
      fd.append('description', description)
      fd.append('lat', String(lat))
      fd.append('lng', String(lng))
      fd.append('severity', String(severity))
      if (photo) fd.append('photo', photo)

      const res = await apiRequest('/api/complaints', { method: 'POST', body: fd })
      setSubmitResult(res)
      setTitle('')
      setDescription('')
      setPhoto(null)
      setPhotoPreview(null)
      loadMyComplaints()
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Layout
      title="Citizen Portal"
      subtitle="Report infrastructure issues with photo & GPS, avoid duplicates, and track progress"
    >
      {/* Tab switcher */}
      <div className="mb-5 flex flex-wrap gap-2">
        {[
          { key: 'report', label: 'Report an Issue' },
          { key: 'track', label: `My Complaints (${myComplaints.length})` },
          { key: 'nearby', label: 'Issues Near Me' },
        ].map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
              tab === t.key
                ? 'bg-[#0b3b5b] text-white shadow-sm'
                : 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'report' && (
        <div className="grid gap-6 lg:grid-cols-12">
          <form
            onSubmit={handleSubmit}
            className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-5"
          >
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                1. Issue Category
              </label>
              <div className="grid grid-cols-3 gap-2.5">
                {[
                  { key: 'streetlight', label: 'Streetlight' },
                  { key: 'pothole', label: 'Road / Pothole' },
                  { key: 'drain', label: 'Storm Drain' },
                ].map((c) => (
                  <button
                    key={c.key}
                    type="button"
                    onClick={() => setCategory(c.key)}
                    className={`rounded-xl border px-3 py-2.5 text-sm font-semibold transition ${
                      category === c.key
                        ? 'border-[#0b3b5b] bg-[#0b3b5b]/5 text-[#0b3b5b] ring-1 ring-[#0b3b5b]'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {c.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">Issue Title</label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g., Streetlight flickering & going dark near junction"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#0b3b5b] focus:outline-none focus:ring-2 focus:ring-[#0b3b5b]/15"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
                <textarea
                  required
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe the exact issue and safety risk..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#0b3b5b] focus:outline-none focus:ring-2 focus:ring-[#0b3b5b]/15"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 items-start">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Severity Estimate: <span className="text-[#0b3b5b] font-bold">{severity}/5</span>
                </label>
                <input
                  type="range"
                  min={1}
                  max={5}
                  step={0.5}
                  value={severity}
                  onChange={(e) => setSeverity(Number(e.target.value))}
                  className="w-full accent-[#0b3b5b]"
                />
                <div className="flex justify-between text-[10px] text-slate-400">
                  <span>Minor</span>
                  <span>Moderate</span>
                  <span>Critical Hazard</span>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Photo Evidence (optional)</label>
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-2.5 text-xs font-medium text-slate-600 hover:bg-slate-100">
                  <Camera className="h-4 w-4 text-slate-500" />
                  <span>{photo ? photo.name : 'Upload or take photo'}</span>
                  <input type="file" accept="image/*" className="hidden" onChange={handlePhotoChange} />
                </label>
                {photoPreview && (
                  <img src={photoPreview} alt="preview" className="mt-2 h-20 w-28 rounded-lg object-cover border border-slate-200" />
                )}
              </div>
            </div>

            {error && (
              <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
                {error}
              </div>
            )}

            {submitResult && (
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-900 space-y-1.5">
                <div className="flex items-center gap-2 font-bold text-sm">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  Complaint {submitResult.complaint.complaint_code} submitted!
                </div>
                <div>
                  Linked to asset <strong>#{submitResult.linked_asset.asset_code}</strong>{' '}
                  {submitResult.linked_asset.created_new
                    ? '(new asset auto-registered)'
                    : `(${submitResult.linked_asset.distance_m}m away, ${submitResult.linked_asset.prior_complaints} prior complaints)`}
                </div>
                <div className="inline-flex items-center gap-1.5 rounded bg-white/80 px-2 py-1 text-[11px] border border-emerald-200">
                  <Sparkles className="h-3 w-3 text-teal-600" />
                  AI check: <strong>{submitResult.ai_analysis.verified_category}</strong> ({Math.round(submitResult.ai_analysis.confidence * 100)}% confidence)
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-[#0b3b5b] px-4 py-3 text-sm font-bold text-white shadow-sm hover:bg-[#09304a] disabled:opacity-60 transition"
            >
              {submitting ? 'Submitting & linking to nearest asset...' : 'Submit Complaint'}
            </button>
          </form>

          {/* GPS Pin + Live Duplicate Detection */}
          <div className="lg:col-span-5 space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">2. Pin Exact Location</h2>
                  <p className="text-xs text-slate-500">Click or drag pin — auto-checks 28m radius</p>
                </div>
                <button
                  type="button"
                  onClick={useGps}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Crosshair className="h-3.5 w-3.5 text-[#0b3b5b]" />
                  Use GPS
                </button>
              </div>
              <LocationPicker
                lat={lat}
                lng={lng}
                onChange={(newLat, newLng) => {
                  setLat(newLat)
                  setLng(newLng)
                }}
                heightClass="h-64"
              />
              <div className="flex items-center justify-between text-[11px] text-slate-500 font-mono">
                <span>Lat: {lat}</span>
                <span>Lng: {lng}</span>
              </div>
            </div>

            {/* Duplicate Detection Card */}
            {nearbyCheck && (
              <div
                className={`rounded-2xl border p-4 shadow-sm ${
                  nearbyCheck.has_duplicates
                    ? 'border-amber-300 bg-amber-50'
                    : 'border-slate-200 bg-white'
                }`}
              >
                {nearbyCheck.has_duplicates ? (
                  <div className="space-y-2.5">
                    <div className="flex items-center gap-2 text-xs font-bold text-amber-900">
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                      Possible duplicate within {nearbyCheck.radius_m}m! Upvote instead?
                    </div>
                    {nearbyCheck.duplicates.map((d) => (
                      <div key={d.id} className="flex items-center justify-between gap-2 rounded-lg bg-white p-2.5 border border-amber-200">
                        <div className="min-w-0">
                          <div className="truncate text-xs font-semibold text-slate-900">{d.title}</div>
                          <div className="text-[11px] text-slate-500">
                            {d.complaint_code} · {d.distance_m}m away · #{d.asset_code}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleUpvote(d.id)}
                          className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-amber-500 px-2.5 py-1.5 text-xs font-bold text-white hover:bg-amber-600"
                        >
                          <ThumbsUp className="h-3 w-3" /> {d.upvotes}
                        </button>
                      </div>
                    ))}
                  </div>
                ) : nearbyCheck.matched_asset ? (
                  <div className="text-xs text-slate-700 flex items-start gap-2">
                    <MapPin className="h-4 w-4 text-teal-600 shrink-0 mt-0.5" />
                    <div>
                      Will auto-link to existing asset{' '}
                      <strong className="text-slate-900">#{nearbyCheck.matched_asset.asset_code}</strong>{' '}
                      ({nearbyCheck.matched_asset.distance_m}m away). No active duplicate complaints found.
                    </div>
                  </div>
                ) : (
                  <div className="text-xs text-slate-500">
                    No active duplicates or tracked {category} assets within {nearbyCheck.radius_m}m. Submitting will auto-register a new asset ID.
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'track' && (
        <div className="space-y-4">
          {myComplaints.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              You haven&apos;t submitted any complaints yet.
            </div>
          ) : (
            myComplaints.map((c) => (
              <div key={c.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="font-mono text-xs font-bold text-[#0b3b5b]">{c.complaint_code}</span>
                      <TypeBadge type={c.category} />
                      <StatusBadge status={c.status} />
                      {c.asset_code && (
                        <span className="text-xs font-medium text-slate-500">Asset #{c.asset_code}</span>
                      )}
                    </div>
                    <h3 className="text-sm font-bold text-slate-900">{c.title}</h3>
                    <p className="mt-1 text-xs text-slate-600">{c.description}</p>
                  </div>
                  <div className="text-right text-[11px] text-slate-500">
                    <div>Reported {formatDateTime(c.created_at)}</div>
                    <div className="font-semibold text-slate-700 mt-0.5">{c.upvotes} upvotes</div>
                  </div>
                </div>
                <StatusTimeline status={c.status} />
              </div>
            ))
          )}
        </div>
      )}

      {tab === 'nearby' && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {nearbyIssues.map((c) => (
            <div key={c.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <TypeBadge type={c.category} />
                  <StatusBadge status={c.status} />
                </div>
                <h3 className="text-sm font-bold text-slate-900">{c.title}</h3>
                <p className="mt-1 text-xs text-slate-600 line-clamp-2">{c.description}</p>
              </div>
              <div className="flex items-center justify-between pt-3 border-t border-slate-100 text-xs">
                <span className="text-slate-500">{c.distance_m}m away · #{c.asset_code}</span>
                <button
                  onClick={() => handleUpvote(c.id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 font-semibold text-slate-700 hover:border-[#0b3b5b] hover:text-[#0b3b5b] transition"
                >
                  <ThumbsUp className="h-3 w-3" /> {c.upvotes}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </Layout>
  )
}
