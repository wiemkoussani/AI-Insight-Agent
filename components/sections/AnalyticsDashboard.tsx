'use client'

import { useState, useEffect } from 'react'
import { BarChart3, TrendingUp, FileText, Clock, CheckCircle } from 'lucide-react'

interface Statistics {
  total_jobs: number
  completed_jobs: number
  active_jobs: number
  total_content: number
  content_by_platform: Record<string, number>
  recent_activity: Array<[string, number]>
}

export default function AnalyticsDashboard() {
  const [stats, setStats] = useState<Statistics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const hasLoadedOnce = typeof window !== 'undefined' ? (window as any).__analyticsLoadedOnce === true : false

  useEffect(() => {
    fetchStatistics()
    const id = setInterval(fetchStatistics, 3000)
    return () => clearInterval(id)
  }, [])

  // Respond immediately to optimistic events without waiting for the next poll
  useEffect(() => {
    const onIncrement = () => {
      setStats((prev) => {
        if (!prev) return prev
        const w = window as any
        const optimisticDelta = Number(w.__optimisticActiveJobsDelta || 0)
        return { ...prev, active_jobs: Math.max(0, (Number(prev.active_jobs) || 0) + 1) }
      })
    }
    const onDecrement = () => {
      setStats((prev) => {
        if (!prev) return prev
        return { ...prev, active_jobs: Math.max(0, (Number(prev.active_jobs) || 0) - 1) }
      })
    }
    window.addEventListener('activeJobs:increment', onIncrement)
    window.addEventListener('activeJobs:decrement', onDecrement)
    return () => {
      window.removeEventListener('activeJobs:increment', onIncrement)
      window.removeEventListener('activeJobs:decrement', onDecrement)
    }
  }, [])

  const fetchStatistics = async () => {
    try {
      // Avoid toggling loading after first successful load to prevent UI flicker
      if (!((window as any).__analyticsLoadedOnce)) {
        setLoading(true)
      }
      const response = await fetch('/api/statistics', { cache: 'no-store' })
      const data = await response.json()
      
      if (data.success) {
        setStats((prev) => {
          const next = data.data as Statistics
          const w = window as any
          const serverActive = Number(next.active_jobs) || 0
          const lastServerActive = Number(w.__lastServerActiveJobs || 0)
          let optimisticDelta = Number(w.__optimisticActiveJobsDelta || 0)

          // If server active increased, it likely includes jobs we optimistically counted.
          // Reduce optimistic delta accordingly to avoid double counting.
          if (serverActive > lastServerActive && optimisticDelta > 0) {
            const caughtUp = serverActive - lastServerActive
            optimisticDelta = Math.max(0, optimisticDelta - caughtUp)
            w.__optimisticActiveJobsDelta = optimisticDelta
          }

          // Persist the last server-reported value for next reconciliation
          w.__lastServerActiveJobs = serverActive

          const adjustedActive = Math.max(0, serverActive + optimisticDelta)
          return { ...next, active_jobs: adjustedActive }
        })
        ;(window as any).__analyticsLoadedOnce = true
      } else {
        setError(data.error || 'Failed to fetch statistics')
      }
    } catch (err) {
      setError('Network error occurred')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-500"></div>
        <span className="ml-3 text-gray-600">Loading analytics...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="modern-card p-8 text-center">
        <div className="text-red-600 mb-2 text-lg font-semibold">Failed to load analytics</div>
        <div className="text-red-700 text-sm mb-4">{error}</div>
        <button
          onClick={fetchStatistics}
          className="btn-primary"
          style={{ 
            background: 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)' 
          }}
        >
          Try Again
        </button>
      </div>
    )
  }

  if (!stats) {
    return (
      <div className="text-center py-12 modern-card">
        <BarChart3 className="h-16 w-16 text-gray-400 mx-auto mb-4" />
        <h2 className="heading-3 mb-2">No Data Available</h2>
        <p className="text-gray-600">Upload some files to see analytics</p>
      </div>
    )
  }

  const completionRate = stats.total_jobs > 0 ? (stats.completed_jobs / stats.total_jobs) * 100 : 0

  return (
    <div className="space-y-6">
      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
        <div className="modern-card p-6 modern-card-hover">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Jobs</p>
              <p className="text-3xl font-bold text-gray-900">{stats.total_jobs}</p>
            </div>
            <div className="p-3 bg-primary-100 rounded-xl">
              <FileText className="h-6 w-6 text-primary-600" />
            </div>
          </div>
        </div>

        <div className="modern-card p-6 modern-card-hover">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Active Jobs</p>
              <p className="text-3xl font-bold text-gray-900">{stats?.active_jobs ?? 0}</p>
            </div>
            <div className="p-3 bg-blue-100 rounded-xl">
              <Clock className="h-6 w-6 text-blue-600" />
            </div>
          </div>
        </div>

        <div className="modern-card p-6 modern-card-hover">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Completed</p>
              <p className="text-3xl font-bold text-gray-900">{stats.completed_jobs}</p>
            </div>
            <div className="p-3 bg-green-100 rounded-xl">
              <CheckCircle className="h-6 w-6 text-green-600" />
            </div>
          </div>
        </div>

        <div className="modern-card p-6 modern-card-hover">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Content Pieces</p>
              <p className="text-3xl font-bold text-gray-900">{stats.total_content}</p>
            </div>
            <div className="p-3 bg-accent-100 rounded-xl">
              <TrendingUp className="h-6 w-6 text-accent-600" />
            </div>
          </div>
        </div>
        <div className="modern-card p-6 modern-card-hover">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Success Rate</p>
              <p className="text-3xl font-bold text-gray-900">{completionRate.toFixed(0)}%</p>
            </div>
            <div className="p-3 bg-yellow-100 rounded-xl">
              <Clock className="h-6 w-6 text-yellow-600" />
            </div>
          </div>
        </div>
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Content Distribution */}
        <div className="modern-card p-6">
          <h3 className="heading-3 mb-4">Content Distribution by Platform</h3>
          {Object.keys(stats.content_by_platform).length > 0 ? (
            <div className="space-y-3">
              {Object.entries(stats.content_by_platform).map(([platform, count]) => (
                <div key={platform} className="flex items-center justify-between">
                  <span className="text-sm font-medium text-gray-700 capitalize">
                    {platform.replace('_', ' ')}
                  </span>
                  <div className="flex items-center gap-2">
                    <div className="w-24 bg-gray-200 rounded-full h-2">
                      <div
                        className="bg-gradient-primary h-2 rounded-full"
                        style={{
                          width: `${(count / Math.max(...Object.values(stats.content_by_platform))) * 100}%`
                        }}
                      />
                    </div>
                    <span className="text-sm font-bold text-gray-900 w-8 text-right">{count}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              No content generated yet
            </div>
          )}
        </div>

        {/* Recent Activity */}
        <div className="modern-card p-6">
          <h3 className="heading-3 mb-4">Recent Activity (Last 7 Days)</h3>
          {stats.recent_activity.length > 0 ? (
            <div className="space-y-3">
              {stats.recent_activity.map(([date, count], index) => (
                <div key={date} className="flex items-center justify-between">
                  <span className="text-sm font-medium text-gray-700">
                    {new Date(date).toLocaleDateString()}
                  </span>
                  <div className="flex items-center gap-2">
                    <div className="w-24 bg-gray-200 rounded-full h-2">
                      <div
                        className="bg-gradient-primary h-2 rounded-full"
                        style={{
                          width: `${(count / Math.max(...stats.recent_activity.map(([, c]) => c))) * 100}%`
                        }}
                      />
                    </div>
                    <span className="text-sm font-bold text-gray-900 w-8 text-right">{count}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              No recent activity
            </div>
          )}
        </div>
      </div>

      {/* Platform Breakdown */}
      {Object.keys(stats.content_by_platform).length > 0 && (
        <div className="modern-card p-6">
          <h3 className="heading-3 mb-4">Platform Content</h3>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
            {Object.entries(stats.content_by_platform).map(([platform, count]) => (
              <div key={platform} className="text-center p-4 bg-gray-50 rounded-xl hover:bg-gray-100 transition-colors duration-300">
                <div className="text-2xl font-bold text-primary-600 mb-1">{count}</div>
                <div className="text-sm text-gray-600 capitalize">
                  {platform.replace('_', ' ')}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
