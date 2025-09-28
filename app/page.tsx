'use client'

import { useState, useEffect } from 'react'
import { Upload, BarChart3, FileText, Home, Cpu, Layers, Clock, Search } from 'lucide-react'
import Sidebar from '@/components/layout/Sidebar'
import UploadSection from '@/components/sections/UploadSection'
import AnalyticsDashboard from '@/components/sections/AnalyticsDashboard'
import ContentGallery from '@/components/sections/ContentGallery'

export default function HomePage() {
  const [currentView, setCurrentView] = useState('upload')

  // Listen for custom event to switch to content view
  useEffect(() => {
    const handleSwitchToContent = () => {
      setCurrentView('content')
    }

    window.addEventListener('switchToContent', handleSwitchToContent)
    return () => {
      window.removeEventListener('switchToContent', handleSwitchToContent)
    }
  }, [])

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-gray-50">
      {/* Mobile Header */}
      <div className="md:hidden bg-white border-b border-gray-200 p-4 shadow-soft">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold text-gray-900">AI Insight Agent</h1>
          <span className="text-sm text-gray-600">
            {currentView === 'upload' && 'Upload & Process'}
            {currentView === 'content' && 'Content Gallery'}
            {currentView === 'analytics' && 'Analytics'}
          </span>
        </div>
      </div>

      {/* Sidebar */}
      <Sidebar currentView={currentView} onViewChange={setCurrentView} />
      
      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        <div className="flex-1 p-4 md:p-6 lg:p-8">
          <div className="max-w-7xl mx-auto">
            {/* Page Header */}
            <div className="mb-8">
              <div className="flex items-center gap-4 mb-4">
                <div 
                  className="p-3 rounded-2xl shadow-soft"
                  style={{ 
                    background: 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)' 
                  }}
                >
                  {currentView === 'upload' && <Upload className="h-6 w-6 md:h-7 md:w-7 text-white" />}
                  {currentView === 'content' && <FileText className="h-6 w-6 md:h-7 md:w-7 text-white" />}
                  {currentView === 'analytics' && <BarChart3 className="h-6 w-6 md:h-7 md:w-7 text-white" />}
                </div>
                <div>
                  <h1 className="heading-2">
                    {currentView === 'upload' && 'Upload & Process'}
                    {currentView === 'content' && 'Content Gallery'}
                    {currentView === 'analytics' && 'Analytics Dashboard'}
                  </h1>
                  <p className="text-gray-600 mt-1">
                    {currentView === 'upload' && 'Upload your transcript files and generate multichannel content'}
                    {currentView === 'content' && 'Browse and download generated content'}
                    {currentView === 'analytics' && 'View statistics and performance metrics'}
                  </p>
                </div>
              </div>
            </div>

            {/* Page Content */}
            {currentView === 'upload' && <UploadSection />}
            {currentView === 'content' && <ContentGallery />}
            {currentView === 'analytics' && <AnalyticsDashboard />}
          </div>
        </div>
      </div>
    </div>
  )
}
