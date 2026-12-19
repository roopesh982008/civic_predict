import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, Search, X } from 'lucide-react'
import Layout from '../components/Layout'
import { RecommendationBadge, RiskBadge, TypeBadge } from '../components/RiskBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest, formatDate, formatINR } from '../lib/api'

export default function AssetRegistryPage() {
  const { user } = useAuth()
  const [items, setItems] = useState([])
  const [wards, setWards] = useState([])
  const [wardId, setWardId] = useState('')
  const [assetType, setAssetType] = useState('')
  const [search, setSearch] = useState('')
  const [modalOpen, setModalOpen] = useState(false)

  const [form, setForm] = useState({
    asset_code: '',
    name: '',
    asset_type: 'streetlight',
    ward_id: '',
    lat: '12.9718',
    lng: '77.6415',
    address: '',
    install_date: '2024-01-15',
  })

  const canAdd = user && (user.role === 'officer' || user.role === 'super_admin')

  const load = () => {
    const p = new URLSearchParams({ sort_by: 'risk_desc' })
    if (wardId) p.set('ward_id', wardId)
    if (assetType) p.set('asset_type', assetType)
    if (search) p.set('search', search)
    apiRequest(`/api/assets?${p.toString()}`).then((r) => setItems(r.items || [])).catch(() => {})
  }

  useEffect(() => {
    apiRequest('/api/admin/wards').then((r) => {
      setWards(r.items || [])
      if (r.items?.[0]) setForm((f) => ({ ...f, ward_id: String(r.items[0].id) }))
    }).catch(() => {})
  }, [])

  useEffect(() => {
    const t = setTimeout(load, 200)
    return () => clearTimeout(t)
  }, [wardId, assetType, search])

  const handleCreate = async (e) => {
    e.preventDefault()
    await apiRequest('/api/assets', {
      method: 'POST',
      body: JSON.stringify({
        ...form,
        asset_code: form.asset_code || undefined,
        ward_id: Number(form.ward_id),
        lat: Number(form.lat),
        lng: Number(form.lng),
      }),
    })
    setModalOpen(false)
    load()
  }

  return (
    <Layout
      title="Asset Registry"
      subtitle="Every streetlight, road segment & drain tracked with unique ID, install date & failure history"
      actions={
        canAdd && (
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0b3b5b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#09304a]"
          >
            <Plus className="h-3.5 w-3.5" /> Register Asset
          </button>
        )
      }
    >
      <div className="mb-4 flex flex-wrap gap-2.5">
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search SL-2231, street, drain..."
            className="w-full rounded-lg border border-slate-200 bg-white pl-8 pr-3 py-2 text-xs"
          />
        </div>
        <select value={wardId} onChange={(e) => setWardId(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Wards</option>
          {wards.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
        </select>
        <select value={assetType} onChange={(e) => setAssetType(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Types</option>
          <option value="streetlight">Streetlights</option>
          <option value="pothole">Roads / Potholes</option>
          <option value="drain">Storm Drains</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">Asset ID</th>
              <th className="px-4 py-3">Name &amp; Type</th>
              <th className="px-4 py-3">Ward</th>
              <th className="px-4 py-3">Installed</th>
              <th className="px-4 py-3">Complaints</th>
              <th className="px-4 py-3">Total Repair Cost</th>
              <th className="px-4 py-3">Risk</th>
              <th className="px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((a) => (
              <tr key={a.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <Link to={`/assets/${a.id}`} className="font-mono font-bold text-[#0b3b5b] hover:underline">
                    #{a.asset_code}
                  </Link>
                </td>
                <td className="px-4 py-3">
                  <div className="font-semibold text-slate-900">{a.name}</div>
                  <div className="mt-0.5"><TypeBadge type={a.asset_type} /></div>
                </td>
                <td className="px-4 py-3 text-slate-700">{a.ward_code}</td>
                <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatDate(a.install_date)}</td>
                <td className="px-4 py-3 tabular-nums">
                  <strong>{a.total_complaints}</strong>
                  <span className="text-slate-400"> ({a.open_complaints} open)</span>
                </td>
                <td className="px-4 py-3 tabular-nums text-slate-700">{formatINR(a.total_repair_cost_inr)}</td>
                <td className="px-4 py-3"><RiskBadge level={a.risk_level} score={a.risk_score} /></td>
                <td className="px-4 py-3"><RecommendationBadge recommendation={a.recommendation} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <form onSubmit={handleCreate} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl space-y-3.5">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Register New Asset</h2>
              <button type="button" onClick={() => setModalOpen(false)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-semibold text-slate-700">Asset Code (optional)</label>
                <input value={form.asset_code} onChange={(e) => setForm({ ...form, asset_code: e.target.value })} placeholder="SL-2401" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Type</label>
                <select value={form.asset_type} onChange={(e) => setForm({ ...form, asset_type: e.target.value })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                  <option value="streetlight">Streetlight</option>
                  <option value="pothole">Road Segment</option>
                  <option value="drain">Storm Drain</option>
                </select>
              </div>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="CMH Road Pole #2401" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-semibold text-slate-700">Ward</label>
                <select value={form.ward_id} onChange={(e) => setForm({ ...form, ward_id: e.target.value })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                  {wards.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Install Date</label>
                <input type="date" required value={form.install_date} onChange={(e) => setForm({ ...form, install_date: e.target.value })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-semibold text-slate-700">Latitude</label>
                <input required value={form.lat} onChange={(e) => setForm({ ...form, lat: e.target.value })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Longitude</label>
                <input required value={form.lng} onChange={(e) => setForm({ ...form, lng: e.target.value })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold">Cancel</button>
              <button type="submit" className="rounded-lg bg-[#0b3b5b] px-4 py-2 text-xs font-semibold text-white">Create Asset</button>
            </div>
          </form>
        </div>
      )}
    </Layout>
  )
}
