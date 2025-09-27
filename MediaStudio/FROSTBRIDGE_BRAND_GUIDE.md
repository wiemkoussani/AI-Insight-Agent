# 🎨 FrostBridge Media Studio - Brand & Design System Guide

## 🏢 **Platform Branding**

### **Brand Name**
- **Primary**: FrostBridge Media Studio
- **Tagline**: "Professional Video Processing Platform powered by GroqX Technology"
- **Alternative**: FrostBridge (short form)

### **Logo Design**
The logo consists of two main elements:

#### **Main Logo Icon**
- **Shape**: Rounded square (border-radius: 16px)
- **Background**: Gradient `linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)`
- **Icon**: Snowflake (Lucide React icon) in white
- **Shadow**: `shadow-lg` with hover scale effect (1.05x)

#### **Accent Badge**
- **Position**: Top-right corner of main logo
- **Shape**: Small white circle
- **Icon**: Lightning bolt (Zap icon) in purple (#8B5CF6)
- **Size**: 16px × 16px

#### **Text Logo**
- **Text**: "FrostBridge Media Studio"
- **Font**: Bold (font-weight: 700)
- **Size**: 2xl (24px)
- **Color**: Gradient from blue-600 to purple-600
- **Effect**: Background-clip text with transparent fill

## 🎨 **Color Palette**

### **Primary Colors**
```css
--frost-primary: #0EA5E9        /* Sky Blue */
--frost-primary-dark: #0284C7   /* Darker Sky Blue */
--frost-secondary: #06B6D4      /* Cyan */
--frost-accent: #8B5CF6         /* Purple */
```

### **Neutral Colors**
```css
--frost-gray-50: #F8FAFC        /* Very Light Gray */
--frost-gray-100: #F1F5F9       /* Light Gray */
--frost-gray-200: #E2E8F0       /* Border Gray */
--frost-gray-300: #CBD5E1       /* Medium Light Gray */
--frost-gray-400: #94A3B8       /* Medium Gray */
--frost-gray-500: #64748B       /* Text Gray */
--frost-gray-600: #475569       /* Dark Text Gray */
--frost-gray-700: #334155       /* Darker Text */
--frost-gray-800: #1E293B       /* Very Dark */
--frost-gray-900: #0F172A       /* Almost Black */
```

### **Semantic Colors**
```css
--frost-success: #10B981        /* Green */
--frost-warning: #F59E0B        /* Amber */
--frost-error: #EF4444          /* Red */
--frost-info: #3B82F6           /* Blue */
--frost-processing: #F97316     /* Orange */
```

## 🌈 **Gradient System**

### **Primary Gradients**
```css
/* Main Brand Gradient */
background: linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%);

/* Secondary Gradient */
background: linear-gradient(135deg, #F8FAFC 0%, #E2E8F0 100%);

/* Accent Gradient */
background: linear-gradient(135deg, #8B5CF6 0%, #06B6D4 100%);

/* Media Processing Gradient */
background: linear-gradient(135deg, #0EA5E9 0%, #F97316 50%, #8B5CF6 100%);
```

## 📝 **Typography**

### **Font Stack**
```css
font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
```

### **Text Hierarchy**
- **H1**: `text-3xl font-bold` (30px, bold) - Main headings
- **H2**: `text-2xl font-semibold` (24px, semi-bold) - Section headings  
- **H3**: `text-xl font-medium` (20px, medium) - Subsection headings
- **Body**: `text-base` (16px) - Regular text
- **Small**: `text-sm` (14px) - Secondary text
- **Caption**: `text-xs` (12px) - Labels and captions

### **Special Text Effects**
```css
/* Gradient Text */
.gradient-text {
  background: linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
```

## 🎯 **Component Styling**

### **Cards**
```css
.frost-card {
  background: white;
  border-radius: 16px;
  border: 1px solid #E2E8F0;
  box-shadow: 0 1px 2px 0 rgba(15, 23, 42, 0.05);
  transition: all 0.3s ease;
}

.frost-card:hover {
  box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.1);
  transform: translateY(-2px);
}
```

### **Primary Buttons**
```css
.frost-button-primary {
  background: linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%);
  color: white;
  border: none;
  border-radius: 12px;
  padding: 12px 24px;
  font-weight: 600;
  font-size: 14px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 1px 2px 0 rgba(15, 23, 42, 0.05);
  position: relative;
  overflow: hidden;
  cursor: pointer;
}

.frost-button-primary::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.5s ease;
}

.frost-button-primary:hover::before {
  left: 100%;
}

.frost-button-primary:hover {
  transform: translateY(-2px) scale(1.02);
  box-shadow: 0 10px 15px -3px rgba(15, 23, 42, 0.1);
}
```

### **Secondary Buttons**
```css
.frost-button-secondary {
  background: white;
  color: #334155;
  border: 2px solid #E2E8F0;
  border-radius: 12px;
  padding: 10px 22px;
  font-weight: 500;
  font-size: 14px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  overflow: hidden;
  cursor: pointer;
}

.frost-button-secondary::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%);
  opacity: 0;
  transition: opacity 0.3s ease;
  z-index: -1;
}

.frost-button-secondary:hover {
  border-color: #0EA5E9;
  color: white;
  transform: translateY(-1px);
  box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.1);
}

.frost-button-secondary:hover::before {
  opacity: 1;
}
```

### **Input Fields**
```css
.frost-input {
  background: white;
  border: 2px solid #E2E8F0;
  border-radius: 12px;
  padding: 16px;
  font-size: 16px;
  transition: all 0.3s ease;
  outline: none;
  width: 100%;
}

.frost-input:focus {
  border-color: #0EA5E9;
  box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.1);
  transform: translateY(-1px);
}
```

## 🎭 **Status Indicators**

### **Processing States**
```css
.status-processing {
  color: #F97316;
  background-color: rgba(249, 115, 22, 0.1);
  border: 1px solid rgba(249, 115, 22, 0.2);
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}

.status-success {
  color: #10B981;
  background-color: rgba(16, 185, 129, 0.1);
  border: 1px solid rgba(16, 185, 129, 0.2);
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}

.status-error {
  color: #EF4444;
  background-color: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.2);
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}

.status-waiting {
  color: #F59E0B;
  background-color: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.2);
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}
```

## ✨ **Animations & Effects**

### **Hover Effects**
- **Scale**: `hover:scale-105` (5% scale increase)
- **Transform**: `translateY(-2px)` (subtle lift)
- **Transition**: `transition-all duration-300 ease`

### **Loading Animations**
```css
@keyframes shimmer {
  0% { left: -100%; }
  100% { left: 100%; }
}

.processing-progress {
  background: linear-gradient(135deg, #0EA5E9 0%, #F97316 50%, #8B5CF6 100%);
  height: 8px;
  border-radius: 4px;
  overflow: hidden;
  position: relative;
}

.processing-progress::after {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.4), transparent);
  animation: shimmer 2s infinite;
}

@keyframes fade-in {
  from { 
    opacity: 0; 
    transform: translateY(10px); 
  }
  to { 
    opacity: 1; 
    transform: translateY(0); 
  }
}

.animate-fade-in {
  animation: fade-in 0.5s ease-out;
}

@keyframes pulse-glow {
  0%, 100% { 
    box-shadow: 0 0 0 0 rgba(14, 165, 233, 0.4); 
  }
  50% { 
    box-shadow: 0 0 0 10px rgba(14, 165, 233, 0); 
  }
}

.animate-pulse-glow {
  animation: pulse-glow 2s infinite;
}
```

### **Glass Morphism**
```css
.frost-glass {
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.3);
}
```

## 📱 **Media Upload Zone**

```css
.media-upload-zone {
  border: 2px dashed #CBD5E1;
  border-radius: 12px;
  padding: 3rem;
  text-align: center;
  background: rgba(248, 250, 252, 0.5);
  transition: all 0.3s ease;
  cursor: pointer;
}

.media-upload-zone:hover {
  border-color: #0EA5E9;
  background: rgba(14, 165, 233, 0.02);
}

.media-upload-zone.active {
  border-color: #0EA5E9;
  background: rgba(14, 165, 233, 0.05);
  border-style: solid;
}
```

## 📊 **Job Timeline**

```css
.job-timeline {
  position: relative;
}

.job-timeline::before {
  content: '';
  position: absolute;
  left: 2rem;
  top: 0;
  bottom: 0;
  width: 2px;
  background: #E2E8F0;
}

.job-step {
  position: relative;
  padding-left: 4rem;
  padding-bottom: 2rem;
}

.job-step::before {
  content: '';
  position: absolute;
  left: 1.5rem;
  top: 0.5rem;
  width: 1rem;
  height: 1rem;
  border-radius: 50%;
  background: #CBD5E1;
  border: 2px solid white;
  box-shadow: 0 1px 2px 0 rgba(15, 23, 42, 0.05);
}

.job-step.active::before {
  background: #0EA5E9;
  box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.2);
}

.job-step.completed::before {
  background: #10B981;
}

.job-step.error::before {
  background: #EF4444;
}
```

## 🎨 **Design Principles**

### **Visual Hierarchy**
1. **Ice-blue gradient theme** with professional aesthetics
2. **Clean, readable typography** with Inter font family
3. **Consistent spacing** using 8px grid system
4. **Subtle shadows** for depth and layering

### **Interaction Design**
1. **Smooth micro-interactions** (300ms transitions)
2. **Hover states** with scale and shadow changes
3. **Loading states** with shimmer effects
4. **Status feedback** with color-coded indicators

### **Accessibility**
1. **High contrast ratios** for text readability
2. **Focus states** with visible outlines
3. **Semantic HTML** structure
4. **WCAG 2.1 AA compliance** target

## 📱 **Responsive Design**

### **Breakpoints**
- **Mobile**: `max-width: 768px`
- **Tablet**: `768px - 1024px`
- **Desktop**: `1024px+`

### **Mobile Adaptations**
```css
@media (max-width: 768px) {
  .frost-card {
    border-radius: 12px;
    margin: 0 4px;
  }
  
  .frost-button-primary,
  .frost-button-secondary {
    padding: 14px 20px;
    font-size: 16px;
  }
  
  .media-upload-zone {
    padding: 2rem 1rem;
  }
}
```

## 🚀 **Implementation Notes**

### **Technology Stack**
- **CSS Framework**: Tailwind CSS 4
- **Component Library**: Radix UI primitives with custom styling
- **Icons**: Lucide React (Snowflake, Zap, FileVideo, FileAudio, etc.)
- **Animations**: CSS transitions with cubic-bezier easing

### **Logo Implementation (React)**
```tsx
import { Snowflake, Zap } from 'lucide-react'

export default function Logo({ size = 'md', className = '' }) {
  const sizeClasses = {
    sm: 'w-8 h-8',
    md: 'w-12 h-12', 
    lg: 'w-16 h-16'
  }

  const iconSizes = {
    sm: 'w-4 h-4',
    md: 'w-6 h-6',
    lg: 'w-8 h-8'
  }

  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <div className="relative cursor-help">
        <div 
          className={`${sizeClasses[size]} rounded-2xl flex items-center justify-center shadow-lg transition-all duration-300 hover:scale-105`}
          style={{ 
            background: 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)' 
          }}
        >
          <Snowflake className={`${iconSizes[size]} text-white`} />
        </div>
        <div className="absolute -top-1 -right-1 w-4 h-4 bg-white rounded-full flex items-center justify-center shadow-sm">
          <Zap className="w-3 h-3 text-purple-500" />
        </div>
      </div>
      
      <div>
        <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
          FrostBridge Media Studio
        </h1>
      </div>
    </div>
  )
}
```

### **Tailwind Config Extension**
```js
module.exports = {
  theme: {
    extend: {
      colors: {
        frost: {
          primary: {
            DEFAULT: '#0EA5E9',
            dark: '#0284C7',
          },
          secondary: '#06B6D4',
          accent: '#8B5CF6',
          gray: {
            50: '#F8FAFC',
            100: '#F1F5F9',
            200: '#E2E8F0',
            300: '#CBD5E1',
            400: '#94A3B8',
            500: '#64748B',
            600: '#475569',
            700: '#334155',
            800: '#1E293B',
            900: '#0F172A',
          },
          success: '#10B981',
          warning: '#F59E0B',
          error: '#EF4444',
          info: '#3B82F6',
          processing: '#F97316',
        },
      },
      backgroundImage: {
        'frost-gradient-primary': 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)',
        'frost-gradient-secondary': 'linear-gradient(135deg, #F8FAFC 0%, #E2E8F0 100%)',
        'frost-gradient-accent': 'linear-gradient(135deg, #8B5CF6 0%, #06B6D4 100%)',
        'frost-gradient-media': 'linear-gradient(135deg, #0EA5E9 0%, #F97316 50%, #8B5CF6 100%)',
      },
      boxShadow: {
        'frost-sm': '0 1px 2px 0 rgba(15, 23, 42, 0.05)',
        'frost-md': '0 4px 6px -1px rgba(15, 23, 42, 0.1)',
        'frost-lg': '0 10px 15px -3px rgba(15, 23, 42, 0.1)',
        'frost-xl': '0 20px 25px -5px rgba(15, 23, 42, 0.1)',
      },
    },
  },
}
```

## 🎯 **Usage Examples**

### **Button Classes**
```html
<!-- Primary Button -->
<button class="frost-button-primary">Process Video</button>

<!-- Secondary Button -->
<button class="frost-button-secondary">Cancel</button>

<!-- Status Badge -->
<span class="status-processing">Processing</span>
<span class="status-success">Completed</span>
<span class="status-error">Failed</span>
```

### **Card Component**
```html
<div class="frost-card">
  <div class="p-6">
    <h3 class="text-xl font-semibold mb-4">Video Processing</h3>
    <p class="text-gray-600">Upload and process your videos with AI-powered tools.</p>
  </div>
</div>
```

### **Upload Zone**
```html
<div class="media-upload-zone">
  <div class="text-center">
    <h3 class="text-lg font-medium mb-2">Drop your video files here</h3>
    <p class="text-gray-500">or click to browse</p>
  </div>
</div>
```

---

**Created**: September 2025  
**Version**: 1.0  
**Platform**: FrostBridge Media Studio  
**Framework**: Next.js + Tailwind CSS + React
