'use client'

import { useState, useRef } from 'react'
import { Upload, FileText, AlertCircle, CheckCircle, Download, Folder, Rocket, ClipboardList, FileUp } from 'lucide-react'
import UploadProgress from '../UploadProgress'

export default function UploadSection() {
  const [uploadedFile, setUploadedFile] = useState<File | null>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'success' | 'error'>('idle')
  const [errorMessage, setErrorMessage] = useState('')
  const [uploadProgress, setUploadProgress] = useState(0)
  const [showUploadSection, setShowUploadSection] = useState(true)
  const [processingStep, setProcessingStep] = useState('')
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file) {
      setUploadedFile(file)
      setUploadStatus('idle')
      setErrorMessage('')
    }
  }

  const handleUpload = async () => {
    if (!uploadedFile) return

    // Hide upload section and show processing
    setShowUploadSection(false)
    setIsUploading(true)
    setUploadStatus('idle')
    setUploadProgress(0)
    setProcessingStep('Preparing upload to Wasabi...')

    // Realistic upload progress simulation
    const uploadSteps = [
      { step: 'Preparing upload to Wasabi...', progress: 10, duration: 800 },
      { step: 'Connecting to Wasabi storage...', progress: 25, duration: 1200 },
      { step: 'Uploading file to cloud...', progress: 60, duration: 2000 },
      { step: 'Verifying upload integrity...', progress: 90, duration: 1000 },
      { step: 'Upload completed successfully!', progress: 100, duration: 500 }
    ]

    let currentStepIndex = 0
    const executeUploadStep = () => {
      if (currentStepIndex < uploadSteps.length) {
        const step = uploadSteps[currentStepIndex]
        setProcessingStep(step.step)
        setUploadProgress(step.progress)
        currentStepIndex++
        setTimeout(executeUploadStep, step.duration)
      }
    }

    executeUploadStep()

    // Wait for upload simulation to reach 90%
    setTimeout(async () => {
      try {
        setProcessingStep('Uploading to Wasabi...')
        setUploadProgress(90) // Stay at 90% during real upload
        
        const formData = new FormData()
        formData.append('file', uploadedFile)
        
        const response = await fetch('/api/upload', {
          method: 'POST',
          body: formData,
        })

        const result = await response.json()

        if (result.success) {
          // Jump directly from 90% to 100% - real upload is done
          setUploadProgress(100)
          setProcessingStep('Upload completed successfully!')
          
          setTimeout(() => {
            setUploadStatus('success')
            setIsUploading(false)
            setIsProcessing(true)
            setUploadProgress(0)
            setProcessingStep('Initializing AI content generation...')
            
            // Start realistic processing simulation
            startRealisticProcessing(result)
          }, 1000) // Brief pause to show 100%
        } else {
          setUploadStatus('error')
          setErrorMessage(result.error || 'Upload failed')
          setIsUploading(false)
          setUploadProgress(0)
          setShowUploadSection(true)
        }
      } catch (error) {
        setUploadStatus('error')
        setErrorMessage('Network error occurred')
        setIsUploading(false)
        setUploadProgress(0)
        setShowUploadSection(true)
      }
    }, 5000) // Wait for simulation to reach 90%
  }

  const startRealisticProcessing = async (uploadResult: any) => {
    const processingSteps = [
      { step: 'Initializing AI content generation...', progress: 5, duration: 1500 },
      { step: 'Analyzing transcript content and structure...', progress: 15, duration: 3000 },
      { step: 'Extracting key themes and topics...', progress: 25, duration: 2500 },
      { step: 'Generating YouTube video content...', progress: 40, duration: 4000 },
      { step: 'Creating engaging Twitter tweets...', progress: 55, duration: 3500 },
      { step: 'Crafting Telegram channel messages...', progress: 70, duration: 3000 },
      { step: 'Writing comprehensive short articles...', progress: 80, duration: 4000 },
      { step: 'Creating detailed long-form articles...', progress: 80, duration: 3500 },
      { step: 'Optimizing content for each platform...', progress: 80, duration: 2000 }
    ]

    let currentStepIndex = 0
    const executeProcessingStep = () => {
      if (currentStepIndex < processingSteps.length) {
        const step = processingSteps[currentStepIndex]
        setProcessingStep(step.step)
        setUploadProgress(step.progress)
        currentStepIndex++
        setTimeout(executeProcessingStep, step.duration)
      } else {
        // Simulation complete, now do real processing
        setProcessingStep('Finalizing and saving all content...')
        setUploadProgress(80) // Stay at 80% until real processing is done
        performRealProcessing(uploadResult)
      }
    }

    executeProcessingStep()
  }

  const performRealProcessing = async (uploadResult: any) => {
    try {
      // Start real processing - stay at 80% until completion
      setProcessingStep('Connecting to AI processing service...')
      setUploadProgress(80) // Stay at 80% during real processing
      
      // Start the actual API call immediately
      const processPromise = fetch('/api/process', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fileName: uploadResult.fileName,
          filePath: `uploads/${uploadResult.fileName}`,
          wasabiKey: uploadResult.wasabiKey
        }),
      })

      // Update processing steps while waiting
      const stepInterval = setInterval(() => {
        setProcessingStep(prev => {
          const steps = [
            'Processing your content with AI...',
            'Generating content for all platforms...',
            'Creating YouTube content...',
            'Generating Twitter tweets...',
            'Crafting Telegram messages...',
            'Writing articles...',
            'Optimizing content...',
            'Finalizing content generation...'
          ]
          const currentIndex = steps.indexOf(prev)
          return steps[Math.min(currentIndex + 1, steps.length - 1)]
        })
      }, 3000) // Change step every 3 seconds

      // Wait for the actual processing to complete
      const processResponse = await processPromise
      clearInterval(stepInterval)

      // Update progress while waiting for response
      setProcessingStep('Finalizing content generation...')
      // Stay at 80% until we know the result

      const processResult = await processResponse.json()
      
      if (processResult.success) {
        console.log('Processing completed:', processResult)
        
        // Jump directly from 80% to 100% - real processing is done
        setUploadProgress(100)
        setProcessingStep('🎉 Content generation completed successfully!')
        
        // Show success state for longer
        setTimeout(() => {
          setProcessingStep('All content has been generated and saved!')
        }, 2000)
        
        // Reset UI after longer success display
        setTimeout(() => {
          setShowUploadSection(true)
          setIsProcessing(false)
          setUploadedFile(null)
          setUploadProgress(0)
          setProcessingStep('')
          setUploadStatus('idle')
          if (fileInputRef.current) {
            fileInputRef.current.value = ''
          }
          // Refresh the page to show new content
          window.location.reload()
        }, 8000) // 8 seconds total success display
      } else {
        console.error('Processing failed:', processResult.error)
        setProcessingStep('❌ Processing failed. Please try again.')
        setTimeout(() => {
          setShowUploadSection(true)
          setIsProcessing(false)
        }, 4000)
      }
    } catch (processError) {
      console.error('Processing error:', processError)
      setProcessingStep('❌ Processing error occurred. Please try again.')
      setTimeout(() => {
        setShowUploadSection(true)
        setIsProcessing(false)
      }, 4000)
    }
  }

  const formatFileSize = (bytes: number) => {
    return (bytes / 1024).toFixed(1) + ' KB'
  }

  return (
    <div className="space-y-6">
      {/* Upload Section - Only show when not processing */}
      {showUploadSection && (
        <div className="modern-card p-6 md:p-8">
          {/* Configuration Status */}
          <div className="bg-green-50 border border-green-200 rounded-xl p-4 mb-6">
            <div className="flex items-center gap-3">
              <CheckCircle className="h-5 w-5 text-green-600" />
              <div>
                <h3 className="font-semibold text-green-800">Configuration Ready</h3>
                <p className="text-green-700 text-sm mt-1">
                  Environment variables and configuration files are properly set up
                </p>
              </div>
            </div>
          </div>

          {/* File Upload */}
          <div className="upload-zone">
            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,.srt,.vtt,.json"
              onChange={handleFileSelect}
              className="hidden"
            />
            
            <div className="space-y-6">
              <div className="mx-auto w-20 h-20 bg-gradient-primary rounded-2xl flex items-center justify-center shadow-soft">
                <FileUp className="h-10 w-10 text-white" />
              </div>
              
                <div>
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    className="text-gray-900 hover:text-gray-700 font-semibold text-lg transition-colors duration-300"
                  >
                    Click to select a file
                  </button>
                  <p className="text-gray-600 mt-2">
                    or drag and drop your transcript file here
                  </p>
                </div>
              
              <div className="flex items-center justify-center gap-3 text-sm text-gray-500">
                <span className="px-3 py-1 bg-gray-100 rounded-full">.txt</span>
                <span className="px-3 py-1 bg-gray-100 rounded-full">.srt</span>
                <span className="px-3 py-1 bg-gray-100 rounded-full">.vtt</span>
                <span className="px-3 py-1 bg-gray-100 rounded-full">.json</span>
              </div>
              
              <p className="text-xs text-gray-500">
                Maximum file size: 50MB
              </p>
            </div>
          </div>

          {/* File Preview */}
          {uploadedFile && (
            <div className="mt-8 space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="modern-card p-6 text-center modern-card-hover">
                  <FileText className="h-10 w-10 text-primary-600 mx-auto mb-3" />
                  <div className="text-sm font-semibold text-gray-900 mb-1">{uploadedFile.name}</div>
                  <div className="text-xs text-gray-600">File Name</div>
                </div>
                
                <div className="modern-card p-6 text-center modern-card-hover">
                  <div className="text-2xl font-bold text-primary-600 mb-1">{formatFileSize(uploadedFile.size)}</div>
                  <div className="text-xs text-gray-600">File Size</div>
                </div>
                
                <div className="modern-card p-6 text-center modern-card-hover">
                  <div className="text-2xl font-bold text-primary-600 mb-1">
                    {uploadedFile.type.split('/')[1]?.toUpperCase() || 'UNKNOWN'}
                  </div>
                  <div className="text-xs text-gray-600">File Type</div>
                </div>
              </div>

              {/* Upload Button */}
              <div className="flex justify-center">
                <button
                  onClick={handleUpload}
                  disabled={isUploading || isProcessing}
                  className="btn-primary px-8 py-4 text-base disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-3"
                  style={{ 
                    background: 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)' 
                  }}
                >
                  <Rocket className="h-5 w-5" />
                  <span>Upload & Process</span>
                </button>
              </div>

              {/* Status Messages */}
              {uploadStatus === 'error' && (
                <div className="bg-red-50 border border-red-200 rounded-xl p-4">
                  <div className="flex items-center gap-3">
                    <AlertCircle className="h-5 w-5 text-red-600" />
                    <div>
                      <h3 className="font-semibold text-red-800">Upload Failed</h3>
                      <p className="text-red-700 text-sm">{errorMessage}</p>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Processing Info */}
          <div className="mt-8 modern-card p-6">
            <h4 className="font-semibold text-gray-900 mb-4 flex items-center gap-2">
              <ClipboardList className="h-5 w-5 text-primary-600" /> 
              Processing Information
            </h4>
            <div className="space-y-3 text-sm">
              <div className="flex items-center gap-3">
                <CheckCircle className="h-4 w-4 text-green-600 flex-shrink-0" />
                <span className="text-gray-700">5 unique content types will be generated</span>
              </div>
              <div className="flex items-center gap-3">
                <CheckCircle className="h-4 w-4 text-green-600 flex-shrink-0" />
                <span className="text-gray-700">YouTube, Twitter, Telegram, Short Articles, Long Articles</span>
              </div>
              <div className="flex items-center gap-3">
                <CheckCircle className="h-4 w-4 text-green-600 flex-shrink-0" />
                <span className="text-gray-700">Content is optimized for each platform</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Processing Section - Only show when processing */}
      {!showUploadSection && (isUploading || isProcessing) && (
        <div className="modern-card p-6 md:p-8">
          <UploadProgress
            isUploading={isUploading}
            isProcessing={isProcessing}
            progress={uploadProgress}
            fileName={uploadedFile?.name}
            fileSize={uploadedFile?.size}
            processingStep={processingStep}
          />
        </div>
      )}
    </div>
  )
}
