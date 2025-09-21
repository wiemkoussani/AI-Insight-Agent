import { NextRequest, NextResponse } from 'next/server'
import { writeFile, mkdir } from 'fs/promises'
import { join } from 'path'
import { existsSync } from 'fs'
import AWS from 'aws-sdk'

// Initialize Wasabi S3 client
const s3 = new AWS.S3({
  endpoint: process.env.WASABI_ENDPOINT || 'https://s3.wasabisys.com',
  region: process.env.WASABI_REGION || 'us-east-1',
  accessKeyId: process.env.WASABI_ACCESS_KEY,
  secretAccessKey: process.env.WASABI_SECRET_KEY,
  s3ForcePathStyle: true
})

export async function POST(request: NextRequest) {
  try {
    const formData = await request.formData()
    const file = formData.get('file') as File

    if (!file) {
      return NextResponse.json({ success: false, error: 'No file provided' }, { status: 400 })
    }

    // Validate file type
    const allowedTypes = ['text/plain', 'application/json', 'text/vtt', 'text/srt']
    if (!allowedTypes.includes(file.type)) {
      return NextResponse.json({ 
        success: false, 
        error: 'Invalid file type. Please upload .txt, .srt, .vtt, or .json files' 
      }, { status: 400 })
    }

    // Validate file size (50MB max)
    const maxSize = 50 * 1024 * 1024 // 50MB
    if (file.size > maxSize) {
      return NextResponse.json({ 
        success: false, 
        error: 'File too large. Maximum size is 50MB' 
      }, { status: 400 })
    }

    // Check if Wasabi credentials are configured
    if (!process.env.WASABI_ACCESS_KEY || !process.env.WASABI_SECRET_KEY) {
      return NextResponse.json({ 
        success: false, 
        error: 'Wasabi credentials not configured. Please set WASABI_ACCESS_KEY and WASABI_SECRET_KEY environment variables.' 
      }, { status: 500 })
    }

    // Convert file to buffer
    const bytes = await file.arrayBuffer()
    const buffer = Buffer.from(bytes)
    const fileName = `${Date.now()}_${file.name}`
    const wasabiKey = `transcripts/${fileName}`

    // Upload to Wasabi
    try {
      const uploadParams = {
        Bucket: process.env.WASABI_INPUT_BUCKET || 'input-transcripts',
        Key: wasabiKey,
        Body: buffer,
        ContentType: file.type
      }

      await s3.upload(uploadParams).promise()
      console.log(`File uploaded to Wasabi: ${wasabiKey}`)
      console.log(`File size: ${file.size} bytes`)
      console.log(`File type: ${file.type}`)

      return NextResponse.json({ 
        success: true, 
        message: 'File uploaded to Wasabi successfully! The file will be processed automatically by the watcher. 🚀',
        fileName: fileName,
        wasabiKey: wasabiKey,
        fileSize: file.size,
        fileType: file.type,
        bucket: process.env.WASABI_INPUT_BUCKET || 'input-transcripts'
      })

    } catch (wasabiError) {
      console.error('Wasabi upload error:', wasabiError)
      return NextResponse.json({ 
        success: false, 
        error: `Wasabi upload failed: ${wasabiError instanceof Error ? wasabiError.message : 'Unknown error'}` 
      }, { status: 500 })
    }

  } catch (error) {
    console.error('Upload error:', error)
    return NextResponse.json({ 
      success: false, 
      error: 'Upload failed' 
    }, { status: 500 })
  }
}
