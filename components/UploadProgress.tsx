'use client'

import { useState, useEffect } from 'react'
import { CheckCircle, Upload, Sparkles, Zap, Rocket, Star, Brain, FileText, Youtube, Send, Target, Wand2, PartyPopper, Hash, BookOpen, FileUp } from 'lucide-react'

interface UploadProgressProps {
  isUploading: boolean
  isProcessing: boolean
  progress: number
  fileName?: string
  fileSize?: number
  processingStep?: string
}

const cuteMessages = [
  "Launching your file into the digital universe...",
  "Adding some AI magic to your content...",
  "Preparing to create amazing content...",
  "Your file is getting the VIP treatment...",
  "Almost ready to transform your transcript...",
  "Crafting beautiful content for you...",
  "Heating up the content generation engine...",
  "Making your content shine bright...",
  "Setting up the content circus...",
  "Preparing the content theater..."
]

const processingMessages = [
  "AI is analyzing your content...",
  "Generating YouTube content...",
  "Creating Twitter tweets...",
  "Crafting Telegram messages...",
  "Writing short articles...",
  "Creating long articles...",
  "Optimizing for each platform...",
  "Adding the final touches...",
  "Almost ready to dazzle you..."
]

export default function UploadProgress({ 
  isUploading, 
  isProcessing, 
  progress, 
  fileName, 
  fileSize,
  processingStep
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

  // Rotate through messages or use processingStep
  useEffect(() => {
    if (isUploading || isProcessing) {
      if (processingStep) {
        setCurrentMessage(processingStep)
      } else {
        const messages = isUploading ? cuteMessages : processingMessages
        let messageIndex = 0
        
        const interval = setInterval(() => {
          setCurrentMessage(messages[messageIndex])
          messageIndex = (messageIndex + 1) % messages.length
        }, 2000)
        
        return () => clearInterval(interval)
      }
    }
  }, [isUploading, isProcessing, processingStep])

  // Show celebration when upload completes
  useEffect(() => {
    if (!isUploading && !isProcessing && progress === 100) {
      setShowCelebration(true)
      setTimeout(() => setShowCelebration(false), 3000)
    }
  }, [isUploading, isProcessing, progress])

  if (!isUploading && !isProcessing && progress !== 100) return null

  // Calculate progress for the file info rectangle
  const fileInfoProgress = isUploading ? progress * 0.5 : isProcessing ? 50 + (progress * 0.5) : 100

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
              {isUploading && <FileUp className="h-8 w-8 text-white animate-pulse" />}
              {isProcessing && <Brain className="h-8 w-8 text-white" />}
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
            {isUploading && 'Uploading to Wasabi'}
            {isProcessing && 'Generating AI Content'}
            {!isUploading && !isProcessing && progress === 100 && <><PartyPopper className="h-5 w-5 inline mr-1" /> Processing Complete!</>}
          </h3>
          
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
                <div className="text-lg font-bold text-blue-600">{Math.round(fileInfoProgress)}%</div>
                <div className="text-xs text-gray-500">Complete</div>
              </div>
            </div>
          </div>
        )}

        {/* Progress Bar - Only show when no detailed steps are shown */}
        {!((isUploading && processingStep) || (isProcessing && processingStep)) && (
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
        )}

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
            {isProcessing ? <Brain className="h-4 w-4 animate-pulse" /> : <CheckCircle className="h-4 w-4" />}
            <span>AI Processing</span>
          </div>
        </div>

        {/* Processing Steps */}
        {isProcessing && processingStep && (
          <div className="mt-6 bg-white rounded-lg p-6 border border-gray-200 shadow-sm">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 bg-gradient-to-r from-purple-500 to-pink-500 rounded-full flex items-center justify-center animate-pulse">
                <Wand2 className="h-6 w-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="font-semibold text-gray-800 text-lg mb-2">{processingStep}</p>
                <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
                  <div 
                    className="h-full bg-gradient-to-r from-purple-500 via-pink-500 to-indigo-500 rounded-full transition-all duration-1000 ease-out relative"
                    style={{ width: `${progress}%` }}
                  >
                    {/* Shimmer effect */}
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white to-transparent opacity-40 animate-pulse"></div>
                    {/* Moving highlight */}
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white to-transparent opacity-60 animate-ping"></div>
                  </div>
                </div>
                <div className="flex justify-between text-sm text-gray-500 mt-2">
                  <span>
                    {progress >= 80 && progress < 100 ? 'Finalizing...' : 'Processing...'}
                  </span>
                  <span className="font-semibold">{progress}%</span>
                </div>
                {/* Real-time processing indicator */}
                {progress >= 80 && progress < 100 && (
                  <div className="mt-3 flex items-center gap-2 text-sm text-blue-600">
                    <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse"></div>
                    <span>AI is actively generating your content...</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Upload Steps */}
        {isUploading && processingStep && (
          <div className="mt-6 bg-white rounded-lg p-6 border border-gray-200 shadow-sm">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 bg-gradient-to-r from-blue-500 to-indigo-500 rounded-full flex items-center justify-center animate-bounce">
                <Upload className="h-6 w-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="font-semibold text-gray-800 text-lg mb-2">{processingStep}</p>
                <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
                  <div 
                    className="h-full bg-gradient-to-r from-blue-500 to-indigo-500 rounded-full transition-all duration-1000 ease-out relative"
                    style={{ width: `${progress}%` }}
                  >
                    {/* Shimmer effect */}
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white to-transparent opacity-40 animate-pulse"></div>
                    {/* Moving highlight */}
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white to-transparent opacity-60 animate-ping"></div>
                  </div>
                </div>
                <div className="flex justify-between text-sm text-gray-500 mt-2">
                  <span>
                    {progress >= 90 && progress < 100 ? 'Finalizing upload...' : 'Uploading...'}
                  </span>
                  <span className="font-semibold">{progress}%</span>
                </div>
                {/* Real-time upload indicator */}
                {progress >= 90 && progress < 100 && (
                  <div className="mt-3 flex items-center gap-2 text-sm text-blue-600">
                    <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse"></div>
                    <span>Uploading to Wasabi cloud storage...</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Completion Message */}
        {!isUploading && !isProcessing && progress === 100 && (
          <div className="mt-8 text-center">
            <div className="bg-gradient-to-r from-green-50 to-emerald-50 border-2 border-green-200 rounded-2xl p-8 shadow-lg">
              <div className="flex items-center justify-center gap-3 mb-4">
                <div className="w-12 h-12 bg-gradient-to-r from-green-500 to-emerald-500 rounded-full flex items-center justify-center animate-bounce">
                  <CheckCircle className="h-8 w-8 text-white" />
                </div>
                <div>
                  <h3 className="text-2xl font-bold text-green-800 flex items-center gap-2">
                    <PartyPopper className="h-6 w-6 text-yellow-500" />
                    Content Generation Complete!
                    <PartyPopper className="h-6 w-6 text-yellow-500" />
                  </h3>
                </div>
              </div>
              <p className="text-green-700 text-lg mb-4">
                🎉 Your content has been generated for all platforms and is ready to view!
              </p>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mt-6">
                <div className="bg-white rounded-lg p-3 border border-green-200">
                  <Youtube className="h-6 w-6 text-red-500 mx-auto mb-1" />
                  <span className="text-xs text-gray-600">YouTube</span>
                </div>
                <div className="bg-white rounded-lg p-3 border border-green-200">
                  <Hash className="h-6 w-6 text-blue-500 mx-auto mb-1" />
                  <span className="text-xs text-gray-600">Twitter</span>
                </div>
                <div className="bg-white rounded-lg p-3 border border-green-200">
                  <Send className="h-6 w-6 text-blue-400 mx-auto mb-1" />
                  <span className="text-xs text-gray-600">Telegram</span>
                </div>
                <div className="bg-white rounded-lg p-3 border border-green-200">
                  <FileText className="h-6 w-6 text-purple-500 mx-auto mb-1" />
                  <span className="text-xs text-gray-600">Articles</span>
                </div>
                <div className="bg-white rounded-lg p-3 border border-green-200">
                  <BookOpen className="h-6 w-6 text-indigo-500 mx-auto mb-1" />
                  <span className="text-xs text-gray-600">Long Form</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Floating Stars Animation */}
      {showCelebration && (
        <div className="absolute inset-0 pointer-events-none overflow-hidden">
          {[...Array(12)].map((_, i) => (
            <div
              key={i}
              className="absolute animate-ping"
              style={{
                left: `${Math.random() * 100}%`,
                top: `${Math.random() * 100}%`,
                animationDelay: `${Math.random() * 3}s`,
                animationDuration: '2s'
              }}
            >
              <Star className="h-4 w-4 text-yellow-400" />
            </div>
          ))}
          {[...Array(8)].map((_, i) => (
            <div
              key={`sparkle-${i}`}
              className="absolute animate-pulse"
              style={{
                left: `${Math.random() * 100}%`,
                top: `${Math.random() * 100}%`,
                animationDelay: `${Math.random() * 2}s`,
                animationDuration: '1.5s'
              }}
            >
              <Sparkles className="h-3 w-3 text-pink-400" />
            </div>
          ))}
        </div>
      )}

      {/* Processing Particles */}
      {isProcessing && (
        <div className="absolute inset-0 pointer-events-none overflow-hidden">
          {[...Array(6)].map((_, i) => (
            <div
              key={`particle-${i}`}
              className="absolute animate-bounce"
              style={{
                left: `${Math.random() * 100}%`,
                top: `${Math.random() * 100}%`,
                animationDelay: `${Math.random() * 2}s`,
                animationDuration: '3s'
              }}
            >
              <div className="w-2 h-2 bg-gradient-to-r from-purple-400 to-pink-400 rounded-full opacity-60"></div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}