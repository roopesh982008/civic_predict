import React, { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Download, Printer } from 'lucide-react'
import Layout from '../components/Layout'
import { apiRequest, downloadFile, formatINR } from '../lib/api'

const RISK_PIE_COLORS = {
  low: '#16a34a',
  moderate: '#eab308',
  high: '#ea580c',
  critical: '#dc2626',
}

export default function AnalyticsPage() {
  const [data, setData] = useState(null)

  useEffect(() => {
    apiRequest('/api/analytics/summary').then(setData).catch(() => {})
  }, [])

  if (!data) {
    return (
      <Layout title="Analytics & Reports" subtitle="Loading analytics...">
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading charts...
        </div>
      </Layout>
    )
  }

  const mm = data.model_metrics

  return (
    <Layout
      title="Analytics & Reports"
      subtitle="Trends, repeat-failure hotspots, ML feature importances & exportable reports"
      actions={
        <div className="flex gap-2 no-print">
          <button
            onClick={() => downloadFile('/api/analytics/export/priority.csv', 'civicpredict_priority_report.csv')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" /> Priority CSV
          </button>
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0b3b5b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#09304a]"
          >
            <Printer className="h-3.5 w-3.5" /> Print / PDF
          </button>
        </div>
      }
    >
      <div className="grid gap-5 lg:grid-cols-2 mb-6">
        <div className="print-card rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Monthly Complaint Trend by Asset Type</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.monthly_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="streetlight" stroke="#4f46e5" strokeWidth={2} name="Streetlights" />
                <Line type="monotone" dataKey="pothole" stroke="#ea580c" strokeWidth={2} name="Roads/Potholes" />
                <Line type="monotone" dataKey="drain" stroke="#0891b2" strokeWidth={2} name="Drains" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="print-card rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Complaints &amp; Avg Risk by Ward</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_ward}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="ward_code" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="complaints" fill="#0b3b5b" radius={[6, 6, 0, 0]} name="Total Complaints" />
                <Bar dataKey="open" fill="#ea580c" radius={[6, 6, 0, 0]} name="Open" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="print-card rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Asset Risk Level Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.risk_distribution} dataKey="count" nameKey="level" innerRadius={50} outerRadius={85} paddingAngle={3}>
                  {data.risk_distribution.map((entry) => (
                    <Cell key={entry.level} fill={RISK_PIE_COLORS[entry.level] || '#94a3b8'} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="print-card rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-1">Stage 2 ML Model Feature Importance</h2>
          <p className="text-xs text-slate-500 mb-3">
            {mm?.model || 'RandomForestClassifier'}
            {mm?.cv_accuracy ? ` · CV Accuracy ${(mm.cv_accuracy * 100).toFixed(1)}%` : ''}
            {mm?.cv_roc_auc ? ` · ROC-AUC ${mm.cv_roc_auc}` : ''}
          </p>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(mm?.feature_importances || []).slice(0, 7)} layout="vertical" margin={{ left: 40 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 10 }} />
                <YAxis type="category" dataKey="feature" tick={{ fontSize: 10 }} width={135} />
                <Tooltip />
                <Bar dataKey="importance" fill="#0d9488" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Economics callout */}
      <div className="print-card rounded-2xl border border-teal-200 bg-teal-50/70 p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-sm font-bold text-teal-950">Proactive Lifecycle Savings Snapshot</h3>
          <p className="text-xs text-teal-800 mt-0.5">
            Replacing the {data.kpis.replace_recommendations} chronic assets recommended by CivicPredict instead of
            repeating patch visits saves an estimated{' '}
            <strong>{formatINR(data.kpis.estimated_annual_savings_inr)}</strong> annually.
          </p>
        </div>
        <div className="text-right">
          <div className="text-[11px] uppercase tracking-wider text-teal-700">Repeat-failure rate</div>
          <div className="text-2xl font-extrabold text-teal-950">{data.kpis.repeat_failure_rate_pct}%</div>
        </div>
      </div>
    </Layout>
  )
}
