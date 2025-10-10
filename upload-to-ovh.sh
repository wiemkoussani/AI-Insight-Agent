#!/bin/bash
# Script to upload your project to OVH VM
# Run this from your local machine

# Configuration
OVH_IP="YOUR_OVH_VM_IP_HERE"
OVH_USER="root"  # or "ubuntu" depending on your VM setup
LOCAL_PROJECT_PATH="."  # Current directory

echo "🚀 Uploading AI Content Agent to OVH Cloud"
echo "=========================================="

# Check if IP is set
if [ "$OVH_IP" = "YOUR_OVH_VM_IP_HERE" ]; then
    echo "❌ Please update OVH_IP in this script with your actual VM IP address"
    exit 1
fi

echo "📁 Uploading project files to OVH VM ($OVH_IP)..."

# Create remote directory
ssh $OVH_USER@$OVH_IP "mkdir -p /opt/ai-content-agent"

# Upload project files (excluding node_modules, .git, etc.)
rsync -avz --progress \
    --exclude 'node_modules' \
    --exclude '.git' \
    --exclude '.next' \
    --exclude 'venv' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude '.env' \
    --exclude '.env.local' \
    $LOCAL_PROJECT_PATH/ $OVH_USER@$OVH_IP:/opt/ai-content-agent/

echo "✅ Upload completed!"
echo ""
echo "Next steps:"
echo "1. SSH into your OVH VM: ssh $OVH_USER@$OVH_IP"
echo "2. Run the deployment script: cd /opt/ai-content-agent && chmod +x deploy-ovh.sh && ./deploy-ovh.sh"
echo "3. Configure your domain name"
echo "4. Test your application"
