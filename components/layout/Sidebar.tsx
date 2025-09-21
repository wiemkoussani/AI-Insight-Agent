'use client'

import { Home, Upload, Cpu, Layers, Clock, BarChart3 } from 'lucide-react'

interface SidebarProps {
  currentView: string
  onViewChange: (view: string) => void
}

const navigationItems = [
  { id: 'upload', name: 'Upload & Process', icon: Upload, href: '/upload' },
  { id: 'analytics', name: 'Analytics', icon: BarChart3, href: '/analytics' },
  { id: 'content', name: 'Content Gallery', icon: Layers, href: '/content' },
]

export default function Sidebar({ currentView, onViewChange }: SidebarProps) {
  return (
    <div className="hidden md:block w-64 bg-white border-r border-frost-gray-200 shadow-sm">
      <div className="p-6">
        {/* Logo */}
        <div className="flex items-center gap-3 mb-8">
          <div className="p-2 bg-gradient-to-r from-blue-500 to-indigo-600 rounded-xl shadow-lg">
            <Home className="h-6 w-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-frost-gray-900">AI Insight Agent</h1>
            <p className="text-xs text-frost-gray-600">Multichannel Content</p>
          </div>
        </div>

        {/* Navigation */}
        <nav className="space-y-2">
          {navigationItems.map((item) => {
            const Icon = item.icon
            const isActive = currentView === item.id
            
            return (
              <button
                key={item.id}
                onClick={() => onViewChange(item.id)}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-left transition-all duration-200 ${
                  isActive
                    ? 'bg-gradient-to-r from-frost-primary to-frost-secondary text-white shadow-md'
                    : 'text-frost-gray-700 hover:bg-frost-gray-100 hover:text-frost-primary'
                }`}
              >
                <Icon className="h-5 w-5" />
                <span className="font-medium">{item.name}</span>
              </button>
            )
          })}
        </nav>

        {/* Footer */}
        <div className="mt-8 pt-6 border-t border-frost-gray-200">
          <div className="text-center">
            <div className="text-xs text-frost-gray-500 mb-2">Powered by AI</div>
            <div className="text-xs text-frost-gray-400">
              Transform content across platforms
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
