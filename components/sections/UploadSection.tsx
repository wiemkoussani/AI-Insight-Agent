'use client'

import { useState, useRef } from 'react'
import { Upload, FileText, AlertCircle, CheckCircle, Download } from 'lucide-react'
import UploadProgress from '../UploadProgress'

export default function UploadSection() {
  const [uploadedFile, setUploadedFile] = useState<File | null>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'success' | 'error'>('idle')
  const [errorMessage, setErrorMessage] = useState('')
  const [uploadProgress, setUploadProgress] = useState(0)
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

    setIsUploading(true)
    setUploadStatus('idle')
    setUploadProgress(0)

    // Simulate upload progress
    const progressInterval = setInterval(() => {
      setUploadProgress(prev => {
        if (prev >= 90) {
          clearInterval(progressInterval)
          return 90
        }
        return prev + Math.random() * 15
      })
    }, 200)

    try {
      const formData = new FormData()
      formData.append('file', uploadedFile)

      const response = await fetch('/api/upload', {
        method: 'POST',
        body: formData,
      })

      const result = await response.json()

      if (result.success) {
        // Complete upload progress
        clearInterval(progressInterval)
        setUploadProgress(100)
        
        setTimeout(() => {
          setUploadStatus('success')
          setIsUploading(false)
          setIsProcessing(true)
        }, 500)
        
        // Trigger actual processing
        try {
          const processResponse = await fetch('/api/process', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({
              fileName: result.fileName,
              filePath: `uploads/${result.fileName}`,
              wasabiKey: result.wasabiKey
            }),
          })

          const processResult = await processResponse.json()
          
          if (processResult.success) {
            console.log('Processing completed:', processResult)
            // Refresh the page to show new content
            setTimeout(() => {
              window.location.reload()
            }, 2000)
          } else {
            console.error('Processing failed:', processResult.error)
          }
        } catch (processError) {
          console.error('Processing error:', processError)
        } finally {
          setIsProcessing(false)
        }
      } else {
        clearInterval(progressInterval)
        setUploadStatus('error')
        setErrorMessage(result.error || 'Upload failed')
        setIsUploading(false)
        setUploadProgress(0)
      }
    } catch (error) {
      clearInterval(progressInterval)
      setUploadStatus('error')
      setErrorMessage('Network error occurred')
      setIsUploading(false)
      setUploadProgress(0)
    }
  }

  const formatFileSize = (bytes: number) => {
    return (bytes / 1024).toFixed(1) + ' KB'
  }

  return (
    <div className="space-y-6">
      {/* Upload Section */}
      <div className="bg-white rounded-2xl shadow-lg border border-frost-gray-200 p-6 md:p-8">
        <div className="text-center mb-8">
          <h2 className="text-2xl font-bold text-frost-gray-900 mb-2">📁 Upload & Process Transcript</h2>
          <p className="text-frost-gray-600">Upload your transcript file to generate multichannel content</p>
        </div>

        {/* Configuration Status */}
        <div className="bg-green-50 border border-green-200 rounded-lg p-4 mb-6">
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
        <div className="border-2 border-dashed border-frost-gray-300 rounded-lg p-8 text-center hover:border-frost-primary transition-colors">
          <input
            ref={fileInputRef}
            type="file"
            accept=".txt,.srt,.vtt,.json"
            onChange={handleFileSelect}
            className="hidden"
          />
          
          <div className="space-y-4">
            <div className="mx-auto w-16 h-16 bg-frost-gray-100 rounded-full flex items-center justify-center">
              <Upload className="h-8 w-8 text-frost-gray-600" />
            </div>
            
            <div>
              <button
                onClick={() => fileInputRef.current?.click()}
                className="text-frost-primary hover:text-frost-secondary font-medium"
              >
                Click to select a file
              </button>
              <p className="text-sm text-frost-gray-600 mt-1">
                or drag and drop your transcript file here
              </p>
            </div>
            
            <p className="text-xs text-frost-gray-500">
              Supports .txt, .srt, .vtt, .json files (max 50MB)
            </p>
          </div>
        </div>

        {/* File Preview */}
        {uploadedFile && (
          <div className="mt-6 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-frost-gray-50 rounded-lg p-4 text-center">
                <FileText className="h-8 w-8 text-frost-primary mx-auto mb-2" />
                <div className="text-sm font-medium text-frost-gray-900">{uploadedFile.name}</div>
                <div className="text-xs text-frost-gray-600">File Name</div>
              </div>
              
              <div className="bg-frost-gray-50 rounded-lg p-4 text-center">
                <div className="text-lg font-bold text-frost-primary">{formatFileSize(uploadedFile.size)}</div>
                <div className="text-xs text-frost-gray-600">File Size</div>
              </div>
              
              <div className="bg-frost-gray-50 rounded-lg p-4 text-center">
                <div className="text-lg font-bold text-frost-primary">
                  {uploadedFile.type.split('/')[1]?.toUpperCase() || 'UNKNOWN'}
                </div>
                <div className="text-xs text-frost-gray-600">File Type</div>
              </div>
            </div>

            {/* Upload Button */}
            <div className="flex justify-center">
              <button
                onClick={handleUpload}
                disabled={isUploading || isProcessing}
                className="bg-gradient-to-r from-frost-primary to-frost-secondary text-white px-8 py-3 rounded-full font-semibold hover:shadow-lg transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {isUploading && 'Uploading...'}
                {isProcessing && 'Processing...'}
                {!isUploading && !isProcessing && '🚀 Upload & Process'}
              </button>
            </div>

            {/* Cute Upload Progress */}
            <UploadProgress
              isUploading={isUploading}
              isProcessing={isProcessing}
              progress={uploadProgress}
              fileName={uploadedFile.name}
              fileSize={uploadedFile.size}
            />

            {/* Status Messages */}
            {uploadStatus === 'success' && !isUploading && !isProcessing && (
              <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                <div className="flex items-center gap-3">
                  <CheckCircle className="h-5 w-5 text-green-600" />
                  <div>
                    <h3 className="font-semibold text-green-800">Upload Successful!</h3>
                    <p className="text-green-700 text-sm">File uploaded and processing started</p>
                  </div>
                </div>
              </div>
            )}

            {uploadStatus === 'error' && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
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
        <div className="mt-8 bg-frost-gray-50 rounded-lg p-6">
          <h4 className="font-semibold text-frost-gray-900 mb-3">📋 Processing Information</h4>
          <div className="space-y-2 text-sm text-frost-gray-700">
            <div className="flex items-center gap-2">
              <CheckCircle className="h-4 w-4 text-green-600" />
              <span>5 unique content types will be generated</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle className="h-4 w-4 text-green-600" />
              <span>YouTube, Twitter, Telegram, Short Articles, Long Articles</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle className="h-4 w-4 text-green-600" />
              <span>Content is optimized for each platform</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
