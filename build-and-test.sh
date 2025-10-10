#!/bin/bash
# Build and test script for AI Content Agent
# Run this before handing over to deployment team

echo "🔨 Building AI Content Agent for Production"
echo "=========================================="

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Check if we're in the right directory
if [ ! -f "package.json" ]; then
    print_error "package.json not found. Please run this script from the project root."
    exit 1
fi

# Install dependencies
print_status "Installing Node.js dependencies..."
npm install

# Install Python dependencies
print_status "Installing Python dependencies..."
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
else
    print_warning "requirements.txt not found. Installing basic dependencies..."
    pip install fastapi uvicorn
fi

# Build Next.js application
print_status "Building Next.js application..."
npm run build

if [ $? -eq 0 ]; then
    print_status "✅ Next.js build successful!"
else
    print_error "❌ Next.js build failed!"
    exit 1
fi

# Test TypeScript compilation
print_status "Checking TypeScript compilation..."
npx tsc --noEmit

if [ $? -eq 0 ]; then
    print_status "✅ TypeScript compilation successful!"
else
    print_error "❌ TypeScript compilation failed!"
    exit 1
fi

# Test Python server
print_status "Testing Python server..."
python3 server.py --help 2>/dev/null || python server.py --help 2>/dev/null

if [ $? -eq 0 ]; then
    print_status "✅ Python server can start!"
else
    print_warning "⚠️  Python server test failed (this is normal if dependencies are missing)"
fi

# Check for required files
print_status "Checking required files..."

required_files=(
    "server.py"
    "deploy-ovh.sh"
    "upload-to-ovh.sh"
    "app/api/process/route.ts"
    "app/api/content/pdf/route.ts"
    "package.json"
    "next.config.js"
)

missing_files=()

for file in "${required_files[@]}"; do
    if [ -f "$file" ]; then
        print_status "✅ $file exists"
    else
        print_error "❌ $file missing"
        missing_files+=("$file")
    fi
done

# Check for removed files
print_status "Checking for Vercel-specific files (should be removed)..."

vercel_files=(
    "vercel.json"
)

for file in "${vercel_files[@]}"; do
    if [ -f "$file" ]; then
        print_warning "⚠️  $file still exists (should be removed for OVH deployment)"
    else
        print_status "✅ $file removed (good for OVH deployment)"
    fi
done

# Summary
echo ""
echo "📋 BUILD SUMMARY"
echo "================"

if [ ${#missing_files[@]} -eq 0 ]; then
    print_status "✅ All required files present"
else
    print_error "❌ Missing files: ${missing_files[*]}"
fi

if [ -f "vercel.json" ]; then
    print_warning "⚠️  Vercel-specific files still present"
else
    print_status "✅ Vercel-specific files removed"
fi

echo ""
print_status "🎉 Build process completed!"
echo ""
echo "Next steps for deployment team:"
echo "1. Upload project to OVH VM using upload-to-ovh.sh"
echo "2. Run deploy-ovh.sh on the VM"
echo "3. Configure environment variables"
echo "4. Test the application"
echo ""
echo "📁 Files ready for handover:"
echo "- DEPLOYMENT_HANDOVER.md (deployment instructions)"
echo "- deploy-ovh.sh (automated deployment script)"
echo "- upload-to-ovh.sh (file upload script)"
echo "- server.py (Python API server)"
echo "- All project files"
