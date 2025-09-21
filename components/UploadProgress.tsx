'use client'

import { useState, useEffect } from 'react'
import { CheckCircle, Upload, Sparkles, Zap, Rocket, Star } from 'lucide-react'

interface UploadProgressProps {
  isUploading: boolean
  isProcessing: boolean
  progress: number
  fileName?: string
  fileSize?: number
}

const cuteMessages = [
  "🚀 Launching your file into the digital universe...",
  "✨ Adding some AI magic to your content...",
  "🎯 Preparing to create amazing content...",
  "🌟 Your file is getting the VIP treatment...",
  "⚡ Almost ready to transform your transcript...",
  "🎨 Crafting beautiful content for you...",
  "🔥 Heating up the content generation engine...",
  "💫 Making your content shine bright...",
  "🎪 Setting up the content circus...",
  "🎭 Preparing the content theater..."
]

const processingMessages = [
  "🧠 AI is analyzing your content...",
  "📝 Generating Twitter posts...",
  "🎬 Creating YouTube content...",
  "📱 Crafting Telegram messages...",
  "📄 Writing articles...",
  "🎯 Optimizing for each platform...",
  "✨ Adding the final touches...",
  "🎉 Almost ready to dazzle you..."
]

export default function UploadProgress({ 
  isUploading, 
  isProcessing, 
  progress, 
  fileName, 
  fileSize 
}: UploadProgressProps) {
  const [currentMessage, setCurrentMessage] = useState('')
  const [showCelebration, setShowCelebration] = useState(false)
  const [dots, setDots] = useState('')

  // Animate dots
  useEffect(() => {
    if (isUploading || isProcessing) {
      const interval = setInterval(() => {
        setDots(prev => prev.length >= 3 ? '' : prev + '.')
      }, 500)
      return () => clearInterval(interval)
    }
  }, [isUploading, isProcessing])

  // Rotate through messages
  useEffect(() => {
    if (isUploading || isProcessing) {
      const messages = isUploading ? cuteMessages : processingMessages
      let messageIndex = 0
      
      const interval = setInterval(() => {
        setCurrentMessage(messages[messageIndex])
        messageIndex = (messageIndex + 1) % messages.length
      }, 2000)
      
      return () => clearInterval(interval)
    }
  }, [isUploading, isProcessing])

  // Show celebration when upload completes
  useEffect(() => {
    if (!isUploading && !isProcessing && progress === 100) {
      setShowCelebration(true)
      setTimeout(() => setShowCelebration(false), 3000)
    }
  }, [isUploading, isProcessing, progress])

  if (!isUploading && !isProcessing && progress !== 100) return null

  return (
    <div className="relative">
      {/* Main Progress Card */}
      <div className="bg-gradient-to-br from-blue-50 to-indigo-100 rounded-2xl p-6 md:p-8 border-2 border-blue-200 shadow-lg">
        {/* Header */}
        <div className="text-center mb-6">
          <div className="relative inline-block">
            {/* Animated Upload Icon */}
            <div className={`w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-r from-blue-500 to-indigo-600 flex items-center justify-center transition-all duration-500 ${
              isUploading ? 'animate-bounce' : isProcessing ? 'animate-pulse' : ''
            }`}>
              {isUploading && <Upload className="h-8 w-8 text-white animate-pulse" />}
              {isProcessing && <Zap className="h-8 w-8 text-white" />}
              {!isUploading && !isProcessing && progress === 100 && (
                <CheckCircle className="h-8 w-8 text-white" />
              )}
            </div>
            
            {/* Celebration Animation */}
            {showCelebration && (
              <div className="absolute -top-2 -right-2 animate-ping">
                <Sparkles className="h-6 w-6 text-yellow-400" />
              </div>
            )}
          </div>

          <h3 className="text-xl font-bold text-gray-800 mb-2">
            {isUploading && 'Uploading Your File'}
            {isProcessing && 'Processing Content'}
            {!isUploading && !isProcessing && progress === 100 && 'Upload Complete! 🎉'}
          </h3>
          
          <p className="text-gray-600 text-sm">
            {currentMessage}{dots}
          </p>
        </div>

        {/* File Info */}
        {fileName && (
          <div className="bg-white rounded-lg p-4 mb-6 border border-gray-200">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 bg-blue-100 rounded-full flex items-center justify-center">
                  <Upload className="h-4 w-4 text-blue-600" />
                </div>
                <div>
                  <p className="font-medium text-gray-800 truncate max-w-xs">{fileName}</p>
                  {fileSize && (
                    <p className="text-sm text-gray-500">
                      {(fileSize / 1024).toFixed(1)} KB
                    </p>
                  )}
                </div>
              </div>
              <div className="text-right">
                <div className="text-lg font-bold text-blue-600">{progress}%</div>
                <div className="text-xs text-gray-500">Complete</div>
              </div>
            </div>
          </div>
        )}

        {/* Progress Bar */}
        <div className="mb-6">
          <div className="flex justify-between text-sm text-gray-600 mb-2">
            <span>Progress</span>
            <span>{progress}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
            <div 
              className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 rounded-full transition-all duration-500 ease-out relative"
              style={{ width: `${progress}%` }}
            >
              {/* Shimmer effect */}
              <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white to-transparent opacity-30 animate-pulse"></div>
            </div>
          </div>
        </div>

        {/* Status Icons */}
        <div className="flex justify-center gap-4">
          <div className={`flex items-center gap-2 px-3 py-2 rounded-full text-sm ${
            isUploading ? 'bg-blue-100 text-blue-700' : 'bg-green-100 text-green-700'
          }`}>
            <CheckCircle className="h-4 w-4" />
            <span>Upload</span>
          </div>
          
          <div className={`flex items-center gap-2 px-3 py-2 rounded-full text-sm ${
            isProcessing ? 'bg-yellow-100 text-yellow-700' : progress === 100 ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'
          }`}>
            {isProcessing ? <Rocket className="h-4 w-4 animate-bounce" /> : <CheckCircle className="h-4 w-4" />}
            <span>Process</span>
          </div>
        </div>

        {/* Completion Message */}
        {!isUploading && !isProcessing && progress === 100 && (
          <div className="mt-6 text-center">
            <div className="bg-green-50 border border-green-200 rounded-lg p-4">
              <div className="flex items-center justify-center gap-2 mb-2">
                <Star className="h-5 w-5 text-yellow-500" />
                <span className="font-semibold text-green-800">Upload Successful!</span>
                <Star className="h-5 w-5 text-yellow-500" />
              </div>
              <p className="text-green-700 text-sm">
                Your file has been uploaded and is ready for processing! 🚀
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Floating Stars Animation */}
      {showCelebration && (
        <div className="absolute inset-0 pointer-events-none overflow-hidden">
          {[...Array(6)].map((_, i) => (
            <div
              key={i}
              className="absolute animate-ping"
              style={{
                left: `${Math.random() * 100}%`,
                top: `${Math.random() * 100}%`,
                animationDelay: `${Math.random() * 2}s`,
                animationDuration: '2s'
              }}
            >
              <Star className="h-4 w-4 text-yellow-400" />
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
