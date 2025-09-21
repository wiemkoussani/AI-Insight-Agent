'use client'

import { useState } from 'react'
import { Upload, BarChart3, FileText, Home, Cpu, Layers, Clock, Search } from 'lucide-react'
import Sidebar from '@/components/layout/Sidebar'
import UploadSection from '@/components/sections/UploadSection'
import AnalyticsDashboard from '@/components/sections/AnalyticsDashboard'
import ContentGallery from '@/components/sections/ContentGallery'

export default function HomePage() {
  const [currentView, setCurrentView] = useState('upload')

  return (
    <div className="min-h-screen flex flex-col md:flex-row" style={{ background: 'var(--frost-gray-50)' }}>
      {/* Mobile Header */}
      <div className="md:hidden bg-white border-b border-frost-gray-200 p-4">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold text-frost-gray-900">AI Insight Agent</h1>
          <span className="text-sm text-frost-gray-600">
            {currentView === 'upload' && 'Upload & Process'}
            {currentView === 'analytics' && 'Analytics'}
            {currentView === 'content' && 'Content Gallery'}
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
            <div className="mb-6 md:mb-8">
              <div className="flex items-center gap-3 mb-4">
                <div className="p-2 bg-gradient-to-r from-blue-500 to-indigo-600 rounded-xl shadow-lg">
                  {currentView === 'upload' && <Upload className="h-5 w-5 md:h-6 md:w-6 text-white" />}
                  {currentView === 'analytics' && <BarChart3 className="h-5 w-5 md:h-6 md:w-6 text-white" />}
                  {currentView === 'content' && <FileText className="h-5 w-5 md:h-6 md:w-6 text-white" />}
                </div>
                <h1 className="text-2xl md:text-3xl font-bold text-frost-gray-900">
                  {currentView === 'upload' && 'Upload & Process'}
                  {currentView === 'analytics' && 'Analytics Dashboard'}
                  {currentView === 'content' && 'Content Gallery'}
                </h1>
              </div>
              <p className="text-sm md:text-base text-frost-gray-600">
                {currentView === 'upload' && 'Upload your transcript files and generate multichannel content'}
                {currentView === 'analytics' && 'View statistics and performance metrics'}
                {currentView === 'content' && 'Browse and download generated content'}
              </p>
            </div>

            {/* Page Content */}
            {currentView === 'upload' && <UploadSection />}
            {currentView === 'analytics' && <AnalyticsDashboard />}
            {currentView === 'content' && <ContentGallery />}
          </div>
        </div>
      </div>
    </div>
  )
}
