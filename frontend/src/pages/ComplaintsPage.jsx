import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Download, Search } from 'lucide-react'
import Layout from '../components/Layout'
import { StatusBadge, TypeBadge } from '../components/RiskBadge'
import { apiRequest, downloadFile, formatDateTime } from '../lib/api'

export default function ComplaintsPage() {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [wards, setWards] = useState([])
  const [staff, setStaff] = useState([])

  const [wardId, setWardId] = useState('')
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [search, setSearch] = useState('')
  const [toast, setToast] = useState('')

  const load = () => {
    const p = new URLSearchParams({ limit: '100' })
    if (wardId) p.set('ward_id', wardId)
    if (category) p.set('category', category)
    if (status) p.set('status', status)
    if (dateFrom) p.set('date_from', dateFrom)
    if (search) p.set('search', search)
    apiRequest(`/api/complaints?${p.toString()}`)
      .then((res) => {
        setItems(res.items || [])
        setTotal(res.total || 0)
      })
      .catch(() => {})
  }

  useEffect(() => {
    apiRequest('/api/admin/wards').then((r) => setWards(r.items || [])).catch(() => {})
    apiRequest('/api/admin/staff').then((r) => setStaff(r.items || [])).catch(() => {})
  }, [])

  useEffect(() => {
    const t = setTimeout(load, 200)
    return () => clearTimeout(t)
  }, [wardId, category, status, dateFrom, search])

  const assignStaff = async (complaintId, staffId) => {
    if (!staffId) return
    await apiRequest(`/api/complaints/${complaintId}/assign`, {
      method: 'PATCH',
      body: JSON.stringify({ assigned_to_id: Number(staffId) }),
    })
    setToast('Assigned to field engineer & sent notification.')
    load()
  }

  return (
    <Layout
      title="Complaint Management"
      subtitle={`Showing ${items.length} of ${total} complaints — citizen phone numbers masked for privacy`}
      actions={
        <button
          onClick={() => downloadFile('/api/analytics/export/complaints.csv', 'civicpredict_complaints.csv')}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-3.5 w-3.5" /> Export CSV
        </button>
      }
    >
      {toast && (
        <div className="mb-3 rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs font-medium text-emerald-800">
          {toast}
        </div>
      )}

      <div className="mb-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID or title..."
            className="w-full rounded-lg border border-slate-200 bg-white pl-8 pr-3 py-2 text-xs"
          />
        </div>
        <select value={wardId} onChange={(e) => setWardId(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Wards</option>
          {wards.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
        </select>
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Categories</option>
          <option value="streetlight">Streetlight</option>
          <option value="pothole">Pothole / Road</option>
          <option value="drain">Storm Drain</option>
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Statuses</option>
          <option value="submitted">Submitted</option>
          <option value="assigned">Assigned</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
        </select>
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600"
        />
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">ID</th>
              <th className="px-4 py-3">Issue</th>
              <th className="px-4 py-3">Asset</th>
              <th className="px-4 py-3">Ward</th>
              <th className="px-4 py-3">Severity</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Assign Engineer</th>
              <th className="px-4 py-3">Reported</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-bold text-[#0b3b5b]">{c.complaint_code}</td>
                <td className="px-4 py-3 max-w-[260px]">
                  <div className="font-semibold text-slate-900 truncate">{c.title}</div>
                  <div className="mt-0.5 flex items-center gap-1.5">
                    <TypeBadge type={c.category} />
                    {c.is_repeat_failure && (
                      <span className="rounded bg-red-50 px-1 py-0.5 text-[9px] font-bold text-red-700">REPEAT</span>
                    )}
                    <span className="text-[10px] text-slate-400">▲ {c.upvotes}</span>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <Link to={`/assets/${c.asset_id}`} className="font-mono text-xs font-semibold text-[#0b3b5b] hover:underline">
                    #{c.asset_code}
                  </Link>
                </td>
                <td className="px-4 py-3 text-slate-700">{c.ward_code}</td>
                <td className="px-4 py-3 font-bold tabular-nums">{c.severity}/5</td>
                <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                <td className="px-4 py-3">
                  {c.status === 'resolved' ? (
                    <span className="text-slate-500">{c.assigned_to_name || c.contractor_name || 'Completed'}</span>
                  ) : (
                    <select
                      value={c.assigned_to_id || ''}
                      onChange={(e) => assignStaff(c.id, e.target.value)}
                      className="rounded border border-slate-200 bg-white px-2 py-1 text-[11px]"
                    >
                      <option value="">Assign...</option>
                      {staff.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </select>
                  )}
                </td>
                <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatDateTime(c.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Layout>
  )
}
