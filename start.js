#!/usr/bin/env node

const { spawn } = require('child_process')
const path = require('path')
const fs = require('fs')

console.log('🚀 Starting AI Insight Agent...')

// Check if node_modules exists
if (!fs.existsSync(path.join(__dirname, 'node_modules'))) {
  console.log('📦 Installing dependencies...')
  const install = spawn('npm', ['install'], { stdio: 'inherit', shell: true })
  
  install.on('close', (code) => {
    if (code === 0) {
      console.log('✅ Dependencies installed successfully!')
      startDevServer()
    } else {
      console.error('❌ Failed to install dependencies')
      process.exit(1)
    }
  })
} else {
  startDevServer()
}

function startDevServer() {
  console.log('🌐 Starting development server...')
  const dev = spawn('npm', ['run', 'dev'], { stdio: 'inherit', shell: true })
  
  dev.on('close', (code) => {
    console.log(`Development server exited with code ${code}`)
  })
  
  // Handle Ctrl+C
  process.on('SIGINT', () => {
    console.log('\n🛑 Shutting down...')
    dev.kill('SIGINT')
    process.exit(0)
  })
}
