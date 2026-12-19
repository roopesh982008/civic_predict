import React, { useEffect, useState } from 'react'
import { CheckCircle2, Camera, Wrench, X } from 'lucide-react'
import Layout from '../components/Layout'
import { StatusBadge, TypeBadge } from '../components/RiskBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest, formatDateTime } from '../lib/api'

export default function StaffView() {
  const { user } = useAuth()
  const [tasks, setTasks] = useState([])
  const [filter, setFilter] = useState('open')
  const [selected, setSelected] = useState(null)
  const [action, setAction] = useState('')
  const [rootCause, setRootCause] = useState('')
  const [cost, setCost] = useState('2500')
  const [contractor, setContractor] = useState('Kaveri Civic Lighting')
  const [isReplacement, setIsReplacement] = useState(false)
  const [notes, setNotes] = useState('')
  const [beforePhoto, setBeforePhoto] = useState(null)
  const [afterPhoto, setAfterPhoto] = useState(null)
  const [saving, setSaving] = useState(false)
  const [toast, setToast] = useState('')

  const loadTasks = () => {
    const qs = user?.role === 'staff' ? '?assigned_to_me=true&limit=100' : '?limit=80'
    apiRequest(`/api/complaints${qs}`)
      .then((res) => setTasks(res.items || []))
      .catch(() => {})
  }

  useEffect(() => {
    loadTasks()
  }, [user?.id])

  const updateStatus = async (id, status) => {
    await apiRequest(`/api/complaints/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    })
    setToast(`Updated status to ${status.replace('_', ' ')} — citizen notified.`)
    loadTasks()
  }

  const openMaintenanceModal = (comp) => {
    setSelected(comp)
    setAction(
      comp.category === 'streetlight'
        ? 'Replaced LED driver & sealed junction box'
        : comp.category === 'drain'
        ? 'Mechanical desilting & debris clearing'
        : 'Hot-mix asphalt patching & compaction'
    )
    setRootCause(
      comp.category === 'streetlight'
        ? 'Moisture ingress in corroded junction box'
        : comp.category === 'drain'
        ? 'Solid waste blockage & silt buildup'
        : 'Sub-base waterlogging & load fatigue'
    )
    setCost(comp.category === 'streetlight' ? '2800' : comp.category === 'drain' ? '8500' : '9200')
    setContractor(comp.contractor_name || 'Municipal Field Crew')
    setIsReplacement(false)
    setBeforePhoto(null)
    setAfterPhoto(null)
    setNotes('')
  }

  const submitMaintenance = async (e) => {
    e.preventDefault()
    if (!selected) return
    setSaving(true)
    try {
      const fd = new FormData()
      fd.append('asset_id', String(selected.asset_id))
      fd.append('complaint_id', String(selected.id))
      fd.append('action', action)
      fd.append('root_cause', rootCause)
      fd.append('cost_inr', String(cost || 0))
      fd.append('contractor', contractor)
      fd.append('is_replacement', String(isReplacement))
      fd.append('resolve_complaint', 'true')
      if (notes) fd.append('notes', notes)
      if (beforePhoto) fd.append('before_photo', beforePhoto)
      if (afterPhoto) fd.append('after_photo', afterPhoto)

      await apiRequest('/api/maintenance', { method: 'POST', body: fd })
      setToast(`Maintenance logged for #${selected.asset_code} & ${selected.complaint_code} resolved! Citizen notified.`)
      setSelected(null)
      loadTasks()
    } finally {
      setSaving(false)
    }
  }

  const filtered = tasks.filter((t) => {
    if (filter === 'open') return t.status !== 'resolved'
    if (filter === 'resolved') return t.status === 'resolved'
    return true
  })

  return (
    <Layout
      title="Field Staff & Engineer View"
      subtitle="Update repair progress, upload before/after photos, and log maintenance cost"
    >
      {toast && (
        <div className="mb-4 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-600" />{toast}</span>
          <button onClick={() => setToast('')}><X className="h-4 w-4" /></button>
        </div>
      )}

      <div className="mb-4 flex gap-2">
        {[
          { key: 'open', label: `Active Tasks (${tasks.filter((t) => t.status !== 'resolved').length})` },
          { key: 'resolved', label: 'Completed' },
          { key: 'all', label: 'All' },
        ].map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              filter === f.key
                ? 'bg-[#0b3b5b] text-white'
                : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {filtered.map((t) => (
          <div key={t.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-[#0b3b5b]">{t.complaint_code}</span>
                  <TypeBadge type={t.category} />
                  {t.is_repeat_failure && (
                    <span className="rounded bg-red-50 border border-red-200 px-1.5 py-0.5 text-[10px] font-bold text-red-700">
                      REPEAT
                    </span>
                  )}
                </div>
                <StatusBadge status={t.status} />
              </div>
              <h3 className="text-sm font-bold text-slate-900">{t.title}</h3>
              <p className="mt-1 text-xs text-slate-600">{t.description}</p>
              <div className="mt-3 text-[11px] text-slate-500 flex flex-wrap gap-x-4 gap-y-1">
                <span>Asset: <strong className="text-slate-800">#{t.asset_code}</strong></span>
                <span>Ward: {t.ward_code}</span>
                <span>Severity: <strong>{t.severity}/5</strong></span>
                <span>{formatDateTime(t.created_at)}</span>
              </div>
            </div>

            {t.status !== 'resolved' && (
              <div className="flex flex-wrap gap-2 pt-3 border-t border-slate-100">
                {t.status !== 'in_progress' && (
                  <button
                    onClick={() => updateStatus(t.id, 'in_progress')}
                    className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                  >
                    Mark In Progress
                  </button>
                )}
                <button
                  onClick={() => openMaintenanceModal(t)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#0b3b5b] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#09304a]"
                >
                  <Wrench className="h-3.5 w-3.5" />
                  Log Repair &amp; Resolve
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Maintenance log modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <form
            onSubmit={submitMaintenance}
            className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-900">Log Maintenance Record</h2>
                <p className="text-xs text-slate-500">
                  {selected.complaint_code} · Asset #{selected.asset_code}
                </p>
              </div>
              <button type="button" onClick={() => setSelected(null)} className="text-slate-400 hover:text-slate-700">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Repair Action Taken</label>
              <input
                required
                value={action}
                onChange={(e) => setAction(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Root Cause Identified</label>
              <input
                required
                value={rootCause}
                onChange={(e) => setRootCause(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Cost (INR)</label>
                <input
                  type="number"
                  min={0}
                  value={cost}
                  onChange={(e) => setCost(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Contractor / Crew</label>
                <input
                  value={contractor}
                  onChange={(e) => setContractor(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <label className="flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-2.5 text-xs font-medium text-slate-600">
                <Camera className="h-4 w-4" />
                {beforePhoto ? beforePhoto.name : 'Before photo'}
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setBeforePhoto(e.target.files?.[0] || null)} />
              </label>
              <label className="flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-2.5 text-xs font-medium text-slate-600">
                <Camera className="h-4 w-4" />
                {afterPhoto ? afterPhoto.name : 'After photo'}
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setAfterPhoto(e.target.files?.[0] || null)} />
              </label>
            </div>

            <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={isReplacement}
                onChange={(e) => setIsReplacement(e.target.checked)}
                className="rounded border-slate-300 accent-[#0b3b5b]"
              />
              Full asset replacement performed (resets effective age &amp; risk status)
            </label>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-[#0b3b5b] px-4 py-2 text-xs font-semibold text-white hover:bg-[#09304a] disabled:opacity-60"
              >
                {saving ? 'Saving...' : 'Save & Resolve Issue'}
              </button>
            </div>
          </form>
        </div>
      )}
    </Layout>
  )
}
