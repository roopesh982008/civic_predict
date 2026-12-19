import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, ArrowRight, KeyRound, Phone, ShieldCheck, UserCheck, Wrench, MapPin } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export default function LoginPage() {
  const { loginWithOtp, demoLogin } = useAuth()
  const navigate = useNavigate()

  const [phone, setPhone] = useState('+919876543210')
  const [name, setName] = useState('')
  const [otp, setOtp] = useState('')
  const [step, setStep] = useState('phone')
  const [hint, setHint] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const routeByRole = (role) => {
    if (role === 'citizen') return '/citizen'
    if (role === 'staff') return '/staff'
    if (role === 'super_admin') return '/admin'
    return '/dashboard'
  }

  const handleRequestOtp = async (e) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await apiRequest('/api/auth/otp/request', {
        method: 'POST',
        body: JSON.stringify({ phone, name: name || undefined }),
      })
      setHint(res.demo_hint || 'OTP sent!')
      setOtp('123456')
      setStep('otp')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleVerifyOtp = async (e) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const u = await loginWithOtp(phone, otp, name || undefined)
      navigate(routeByRole(u.role))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleQuickDemo = async (role) => {
    setError('')
    setBusy(true)
    try {
      const u = await demoLogin(role)
      navigate(routeByRole(u.role))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-10 px-4">
      <div className="mx-auto w-full max-w-md">
        <Link to="/" className="mb-6 flex items-center justify-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0b3b5b] text-teal-300 shadow">
            <Activity className="h-5 w-5" />
          </div>
          <span className="text-xl font-extrabold text-[#0b3b5b]">CivicPredict</span>
        </Link>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-lg font-bold text-slate-900">Sign in with Mobile OTP</h1>
          <p className="mt-1 text-xs text-slate-500">
            Secure passwordless login for citizens and municipal staff.
          </p>

          {error && (
            <div className="mt-4 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
              {error}
            </div>
          )}

          {step === 'phone' ? (
            <form onSubmit={handleRequestOtp} className="mt-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Mobile Number</label>
                <div className="relative">
                  <Phone className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    type="tel"
                    required
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+919876543210"
                    className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-[#0b3b5b] focus:outline-none focus:ring-2 focus:ring-[#0b3b5b]/15"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Name (for new citizen accounts)</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Optional for existing users"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#0b3b5b] focus:outline-none focus:ring-2 focus:ring-[#0b3b5b]/15"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#0b3b5b] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#09304a] disabled:opacity-60 transition"
              >
                Send OTP <ArrowRight className="h-4 w-4" />
              </button>
            </form>
          ) : (
            <form onSubmit={handleVerifyOtp} className="mt-5 space-y-4">
              {hint && (
                <div className="rounded-lg bg-teal-50 border border-teal-200 px-3 py-2 text-xs text-teal-800">
                  {hint}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Enter 6-digit OTP</label>
                <div className="relative">
                  <KeyRound className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    required
                    value={otp}
                    onChange={(e) => setOtp(e.target.value)}
                    placeholder="123456"
                    className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm tracking-widest font-mono focus:border-[#0b3b5b] focus:outline-none focus:ring-2 focus:ring-[#0b3b5b]/15"
                  />
                </div>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setStep('phone')}
                  className="rounded-lg border border-slate-300 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Change
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="flex-1 rounded-lg bg-[#0b3b5b] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#09304a] disabled:opacity-60"
                >
                  Verify &amp; Sign In
                </button>
              </div>
            </form>
          )}

          <div className="mt-6 pt-5 border-t border-slate-100">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-3 text-center">
              Quick Demo Access
            </div>
            <div className="grid grid-cols-2 gap-2">
              {[
                { role: 'citizen', label: 'Citizen', icon: MapPin },
                { role: 'staff', label: 'Field Engineer', icon: Wrench },
                { role: 'officer', label: 'Ward Officer', icon: UserCheck },
                { role: 'super_admin', label: 'Super Admin', icon: ShieldCheck },
              ].map((b) => {
                const Icon = b.icon
                return (
                  <button
                    key={b.role}
                    type="button"
                    disabled={busy}
                    onClick={() => handleQuickDemo(b.role)}
                    className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-[#0b3b5b]/40 hover:bg-slate-50 transition"
                  >
                    <Icon className="h-3.5 w-3.5 text-[#0b3b5b]" />
                    {b.label}
                  </button>
                )
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
