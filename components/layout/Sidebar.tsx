'use client'

import Image from 'next/image'
import { Zap, Upload, Layers, BarChart3, Snowflake } from 'lucide-react'

interface SidebarProps {
  currentView: string
  onViewChange: (view: string) => void
}

const navigationItems = [
  { id: 'upload', name: 'Upload & Process', icon: Upload, href: '/upload' },
  { id: 'content', name: 'Content Gallery', icon: Layers, href: '/content' },
  { id: 'analytics', name: 'Analytics', icon: BarChart3, href: '/analytics' },
]

export default function Sidebar({ currentView, onViewChange }: SidebarProps) {
  return (
    <div className="hidden md:block w-72 bg-white border-r border-gray-200 shadow-soft">
      <div className="p-6">
        {/* Generation Agent Header */}
        <div className="mb-8">
          <div className="flex items-center gap-3 mb-2">
            <div className="relative">
              <div className="w-12 h-12 rounded-xl bg-gradient-primary flex items-center justify-center shadow-lg">
                <Snowflake className="h-8 w-8 text-white" />
              </div>
              <div className="absolute -top-1 -right-1 w-4 h-4 bg-white rounded-full flex items-center justify-center shadow-sm">
                <Zap className="h-2.5 w-2.5 text-blue-600" />
              </div>
            </div>
            <div className="flex flex-col">
              <h1 className="text-xl font-bold text-gray-900">Generation Agent</h1>
              <p className="text-sm text-gray-600">Multichannel Content</p>
            </div>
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
                className={`nav-item w-full ${isActive ? 'active' : ''}`}
              >
                <Icon className="h-5 w-5" />
                <span className="font-medium">{item.name}</span>
              </button>
            )
          })}
        </nav>

            {/* Footer */}
            <div className="mt-12 pt-6 border-t border-gray-200">
              <div className="text-center">
                <div className="text-xs text-gray-500 mb-4">
                  @2025 FrostLabs
                </div>
                <div className="transition-all duration-300 hover:scale-105">
                  <Image 
                    src="/LOGO.jpeg" 
                    alt="Generation Agent Logo" 
                    width={64} 
                    height={64} 
                    className="rounded-xl shadow-lg mx-auto"
                  />
                </div>
              </div>
            </div>
      </div>
    </div>
  )
}
