import React from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  MapPin,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function LandingPage() {
  const { demoLogin } = useAuth()
  const navigate = useNavigate()

  const enterAs = async (role, dest) => {
    try {
      await demoLogin(role)
      navigate(dest)
    } catch {
      navigate('/login')
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top nav */}
      <header className="border-b border-slate-200 bg-white/90 backdrop-blur sticky top-0 z-30">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0b3b5b] text-teal-300 shadow-sm">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <div className="text-base font-extrabold tracking-tight text-[#0b3b5b]">CivicPredict</div>
              <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
                Predictive Public Infrastructure
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="rounded-lg px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 transition"
            >
              Sign in (OTP)
            </Link>
            <button
              onClick={() => enterAs('officer', '/dashboard')}
              className="rounded-lg bg-[#0b3b5b] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-[#09304a] transition"
            >
              Open Risk Dashboard
            </button>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-br from-[#082c45] via-[#0b3b5b] to-[#0f5266] text-white">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:py-24 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3.5 py-1.5 text-xs font-semibold text-teal-200 ring-1 ring-white/20">
              <Sparkles className="h-3.5 w-3.5" />
              From Reactive Complaints to Asset Lifecycle Intelligence
            </div>
            <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl leading-[1.1]">
              Fix failing roads, drains &amp; streetlights <span className="text-teal-300">before</span> they break.
            </h1>
            <p className="max-w-2xl text-base sm:text-lg text-slate-200 leading-relaxed">
              Normal civic apps wait for a citizen to report a failure. CivicPredict analyzes complaints,
              maintenance logs, GPS clusters, and asset age to score risk from 0–100 and tell municipal
              officers which assets to inspect or replace first.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <button
                onClick={() => enterAs('officer', '/risk-map')}
                className="inline-flex items-center gap-2 rounded-xl bg-teal-400 px-5 py-3 text-sm font-bold text-[#082c45] shadow-lg hover:bg-teal-300 transition"
              >
                Explore Civic Risk Map
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                onClick={() => enterAs('citizen', '/citizen')}
                className="inline-flex items-center gap-2 rounded-xl bg-white/10 px-5 py-3 text-sm font-semibold text-white ring-1 ring-white/25 hover:bg-white/20 transition"
              >
                <MapPin className="h-4 w-4" />
                Report an Issue (Citizen)
              </button>
            </div>
          </div>

          {/* Example prediction card directly from the spec */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl bg-white p-6 text-slate-900 shadow-2xl border border-white/20">
              <div className="flex items-center justify-between gap-2 pb-4 border-b border-slate-100">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Live Prediction Example</div>
                  <div className="text-lg font-extrabold text-slate-900">Streetlight #SL-2231 · Ward 14</div>
                </div>
                <span className="inline-flex h-14 w-14 flex-col items-center justify-center rounded-xl bg-red-600 text-white shadow">
                  <span className="text-xl font-extrabold leading-none">91</span>
                  <span className="text-[9px] uppercase tracking-wider opacity-90">Risk</span>
                </span>
              </div>
              <div className="mt-4 space-y-2.5 text-sm text-slate-600">
                <div className="flex items-center justify-between">
                  <span>Failures in last 6 months</span>
                  <span className="font-bold text-red-600">4 repeat faults</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Stage 1 rule score</span>
                  <span className="font-semibold text-slate-900">Weighted 7-factor model</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Stage 2 ML (Random Forest)</span>
                  <span className="font-semibold text-slate-900">30-day failure probability</span>
                </div>
                <div className="mt-4 rounded-xl bg-red-50 border border-red-200 p-3.5 text-xs text-red-900 leading-relaxed">
                  <strong>Recommendation: Replace, not repair.</strong> Repeated junction box &amp; LED driver
                  repairs are exceeding replacement lifecycle economics.
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Role quick-access cards */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <div className="mb-8 text-center max-w-2xl mx-auto">
          <h2 className="text-2xl font-extrabold text-slate-900 sm:text-3xl">Try every role in one click</h2>
          <p className="mt-2 text-sm text-slate-600">
            Pre-loaded with 3 wards, 105 tracked assets (streetlights, roads, drains), and ~1,000 realistic synthetic complaints.
          </p>
        </div>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              role: 'citizen',
              dest: '/citizen',
              title: 'Citizen Portal',
              desc: 'Report issues with photo & GPS pin, see live 28m duplicate detection, upvote & track status.',
              icon: MapPin,
              color: 'bg-sky-50 text-sky-700',
            },
            {
              role: 'staff',
              dest: '/staff',
              title: 'Field Engineer',
              desc: 'View assigned tasks, update repair status, upload before/after photos & log repair cost.',
              icon: Wrench,
              color: 'bg-amber-50 text-amber-700',
            },
            {
              role: 'officer',
              dest: '/dashboard',
              title: 'Municipal Officer',
              desc: 'Explore the Civic Risk Map, ranked priority list, DBSCAN hotspots, analytics & CSV/PDF reports.',
              icon: BarChart3,
              color: 'bg-teal-50 text-teal-700',
            },
            {
              role: 'super_admin',
              dest: '/admin',
              title: 'Super Admin',
              desc: 'Manage wards, departments, users, bulk CSV/Excel legacy data import & ML scoring runs.',
              icon: ShieldCheck,
              color: 'bg-indigo-50 text-indigo-700',
            },
          ].map((card) => {
            const Icon = card.icon
            return (
              <button
                key={card.role}
                onClick={() => enterAs(card.role, card.dest)}
                className="group flex flex-col text-left rounded-2xl border border-slate-200 bg-white p-6 shadow-sm hover:border-[#0b3b5b]/40 hover:shadow-md transition"
              >
                <div className={`mb-4 flex h-11 w-11 items-center justify-center rounded-xl ${card.color}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-base font-bold text-slate-900 group-hover:text-[#0b3b5b]">{card.title}</h3>
                <p className="mt-2 text-xs text-slate-600 leading-relaxed flex-1">{card.desc}</p>
                <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#0b3b5b]">
                  Launch demo view <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                </div>
              </button>
            )
          })}
        </div>
      </section>

      {/* Architecture & pitch highlights */}
      <section className="border-t border-slate-200 bg-white py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 grid gap-8 md:grid-cols-3">
          {[
            {
              title: 'Explainable Two-Stage AI',
              body: 'Stage 1 uses a transparent 7-factor weighted rule score. Stage 2 adds a Random Forest 30-day failure model & DBSCAN spatial hotspot clustering in a separate Python ML service.',
            },
            {
              title: 'Asset-Centric Registry',
              body: 'Every streetlight, road segment, and drain has a unique ID, GPS coordinates, install date, and linked maintenance history so repeat failures are caught instantly.',
            },
            {
              title: 'Privacy & Onboarding Ready',
              body: 'Citizen phone numbers are never exposed publicly. Legacy municipal records onboard effortlessly via CSV/Excel import tool with validation logs.',
            },
          ].map((item) => (
            <div key={item.title} className="flex gap-3">
              <CheckCircle2 className="h-5 w-5 text-teal-600 shrink-0 mt-0.5" />
              <div>
                <h3 className="text-sm font-bold text-slate-900">{item.title}</h3>
                <p className="mt-1 text-xs text-slate-600 leading-relaxed">{item.body}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="mx-auto max-w-7xl px-4 sm:px-6 mt-10 pt-6 border-t border-slate-100 text-center text-[11px] text-slate-400">
          CivicPredict Prototype · Built with synthetic ward data (Ward 14, Ward 12, Ward 15) — real-world accuracy depends on municipal historical records.
        </div>
      </section>
    </div>
  )
}
