'use client'

import { useState, useEffect } from 'react'
import { BarChart3, TrendingUp, FileText, Clock, CheckCircle } from 'lucide-react'

interface Statistics {
  total_jobs: number
  completed_jobs: number
  total_content: number
  content_by_platform: Record<string, number>
  recent_activity: Array<[string, number]>
}

export default function AnalyticsDashboard() {
  const [stats, setStats] = useState<Statistics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchStatistics()
  }, [])

  const fetchStatistics = async () => {
    try {
      setLoading(true)
      const response = await fetch('/api/statistics')
      const data = await response.json()
      
      if (data.success) {
        setStats(data.data)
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
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-frost-primary"></div>
        <span className="ml-3 text-frost-gray-600">Loading analytics...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
        <div className="text-red-600 mb-2">Failed to load analytics</div>
        <div className="text-red-700 text-sm">{error}</div>
        <button
          onClick={fetchStatistics}
          className="mt-4 bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 transition-colors"
        >
          Try Again
        </button>
      </div>
    )
  }

  if (!stats) {
    return (
      <div className="text-center py-12 bg-frost-gray-50 rounded-lg">
        <BarChart3 className="h-12 w-12 text-frost-gray-400 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-frost-gray-900 mb-2">No Data Available</h2>
        <p className="text-frost-gray-600">Upload some files to see analytics</p>
      </div>
    )
  }

  const completionRate = stats.total_jobs > 0 ? (stats.completed_jobs / stats.total_jobs) * 100 : 0

  return (
    <div className="space-y-6">
      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-frost-gray-600">Total Jobs</p>
              <p className="text-3xl font-bold text-frost-gray-900">{stats.total_jobs}</p>
            </div>
            <div className="p-3 bg-blue-100 rounded-lg">
              <FileText className="h-6 w-6 text-blue-600" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-frost-gray-600">Completed</p>
              <p className="text-3xl font-bold text-frost-gray-900">{stats.completed_jobs}</p>
            </div>
            <div className="p-3 bg-green-100 rounded-lg">
              <CheckCircle className="h-6 w-6 text-green-600" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-frost-gray-600">Content Pieces</p>
              <p className="text-3xl font-bold text-frost-gray-900">{stats.total_content}</p>
            </div>
            <div className="p-3 bg-purple-100 rounded-lg">
              <TrendingUp className="h-6 w-6 text-purple-600" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-frost-gray-600">Success Rate</p>
              <p className="text-3xl font-bold text-frost-gray-900">{completionRate.toFixed(0)}%</p>
            </div>
            <div className="p-3 bg-yellow-100 rounded-lg">
              <Clock className="h-6 w-6 text-yellow-600" />
            </div>
          </div>
        </div>
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Content Distribution */}
        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <h3 className="text-lg font-semibold text-frost-gray-900 mb-4">Content Distribution by Platform</h3>
          {Object.keys(stats.content_by_platform).length > 0 ? (
            <div className="space-y-3">
              {Object.entries(stats.content_by_platform).map(([platform, count]) => (
                <div key={platform} className="flex items-center justify-between">
                  <span className="text-sm font-medium text-frost-gray-700 capitalize">
                    {platform.replace('_', ' ')}
                  </span>
                  <div className="flex items-center gap-2">
                    <div className="w-24 bg-frost-gray-200 rounded-full h-2">
                      <div
                        className="bg-gradient-to-r from-frost-primary to-frost-secondary h-2 rounded-full"
                        style={{
                          width: `${(count / Math.max(...Object.values(stats.content_by_platform))) * 100}%`
                        }}
                      />
                    </div>
                    <span className="text-sm font-bold text-frost-gray-900 w-8 text-right">{count}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-frost-gray-500">
              No content generated yet
            </div>
          )}
        </div>

        {/* Recent Activity */}
        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <h3 className="text-lg font-semibold text-frost-gray-900 mb-4">Recent Activity (Last 7 Days)</h3>
          {stats.recent_activity.length > 0 ? (
            <div className="space-y-3">
              {stats.recent_activity.map(([date, count], index) => (
                <div key={date} className="flex items-center justify-between">
                  <span className="text-sm font-medium text-frost-gray-700">
                    {new Date(date).toLocaleDateString()}
                  </span>
                  <div className="flex items-center gap-2">
                    <div className="w-24 bg-frost-gray-200 rounded-full h-2">
                      <div
                        className="bg-gradient-to-r from-frost-primary to-frost-secondary h-2 rounded-full"
                        style={{
                          width: `${(count / Math.max(...stats.recent_activity.map(([, c]) => c))) * 100}%`
                        }}
                      />
                    </div>
                    <span className="text-sm font-bold text-frost-gray-900 w-8 text-right">{count}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-frost-gray-500">
              No recent activity
            </div>
          )}
        </div>
      </div>

      {/* Platform Breakdown */}
      {Object.keys(stats.content_by_platform).length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
          <h3 className="text-lg font-semibold text-frost-gray-900 mb-4">Platform Performance</h3>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
            {Object.entries(stats.content_by_platform).map(([platform, count]) => (
              <div key={platform} className="text-center p-4 bg-frost-gray-50 rounded-lg">
                <div className="text-2xl font-bold text-frost-primary mb-1">{count}</div>
                <div className="text-sm text-frost-gray-600 capitalize">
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
