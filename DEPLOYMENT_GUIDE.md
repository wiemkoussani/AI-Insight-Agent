# 🚀 AI Content Agent - Simple Deployment Guide

## **What You Need:**
- OVH Cloud account
- Domain name (optional)
- This project folder

## **Step-by-Step Instructions:**

### **1. Create OVH VM**
- Go to OVH Cloud Console
- Create Ubuntu 22.04 LTS instance
- Choose B2-7 (2 vCPUs, 7GB RAM) or B2-15 (2 vCPUs, 15GB RAM)
- Select France (GRA) region
- Note down the **public IP address**

### **2. Upload Project Files**
```bash
# Edit upload-to-ovh.sh and change this line:
OVH_IP="YOUR_ACTUAL_VM_IP_HERE"

# Then run:
chmod +x upload-to-ovh.sh
./upload-to-ovh.sh
```

### **3. Deploy on VM**
```bash
# SSH into your VM
ssh root@YOUR_VM_IP

# Go to project directory
cd /opt/ai-content-agent

# Run deployment script
chmod +x deploy-ovh.sh
./deploy-ovh.sh
```

### **4. Test the Application**
```bash
# Check if services are running
pm2 status

# Test the website
curl http://YOUR_VM_IP

# Test API
curl http://YOUR_VM_IP/health
```

### **5. Configure Domain (Optional)**
```bash
# Edit Nginx config
nano /etc/nginx/sites-available/ai-content-agent

# Change this line:
server_name YOUR_DOMAIN.com www.YOUR_DOMAIN.com;

# Get SSL certificate
certbot --nginx -d YOUR_DOMAIN.com -d www.YOUR_DOMAIN.com
```

## **That's It! 🎉**

**Your application will be running at:**
- Website: `http://YOUR_VM_IP` or `https://YOUR_DOMAIN.com`
- API: `http://YOUR_VM_IP/api/` or `https://YOUR_DOMAIN.com/api/`

## **Useful Commands:**
```bash
# Check status
pm2 status

# View logs
pm2 logs

# Restart services
pm2 restart all

# Monitor resources
pm2 monit
```

## **If Something Goes Wrong:**
1. Check logs: `pm2 logs`
2. Check Nginx: `systemctl status nginx`
3. Check if services are running: `pm2 status`

**The deployment script handles everything automatically - just run it!** 🚀
