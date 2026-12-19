import React, { createContext, useContext, useEffect, useState } from 'react'
import { apiRequest, clearAuthSession, getStoredUser, getToken, setAuthSession } from '../lib/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getStoredUser())
  const [loading, setLoading] = useState(Boolean(getToken()))

  useEffect(() => {
    const token = getToken()
    if (!token) {
      setLoading(false)
      return
    }
    apiRequest('/api/auth/me')
      .then((u) => {
        setUser(u)
        setAuthSession(token, u)
      })
      .catch(() => {
        clearAuthSession()
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const loginWithOtp = async (phone, code, name) => {
    const data = await apiRequest('/api/auth/otp/verify', {
      method: 'POST',
      body: JSON.stringify({ phone, code, name }),
    })
    setAuthSession(data.access_token, data.user)
    setUser(data.user)
    return data.user
  }

  const demoLogin = async (role) => {
    const data = await apiRequest('/api/auth/demo-login', {
      method: 'POST',
      body: JSON.stringify({ role }),
    })
    setAuthSession(data.access_token, data.user)
    setUser(data.user)
    return data.user
  }

  const logout = () => {
    clearAuthSession()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, loginWithOtp, demoLogin, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
