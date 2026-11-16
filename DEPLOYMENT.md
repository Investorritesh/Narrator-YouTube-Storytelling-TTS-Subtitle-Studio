# 🚀 Deployment Guide for Narrator TTS Studio

This guide explains how to deploy Narrator TTS Studio across different cloud platforms and container environments.

---

## 📋 Quick Deployment Matrix

| Platform | Difficulty | Cost | Best For |
|---|---|---|---|
| **Hugging Face Spaces** | ⭐ Easy (1-click) | Free | Instant public web app with HTTPS |
| **Render / Railway** | ⭐ Easy | Free tier / Low | Persistent background web service |
| **Docker / VPS** | ⭐⭐ Intermediate | Self-hosted ($4-$10/mo) | Full control, unlimited usage |
| **Google Colab / Kaggle**| ⭐ Easy | Free (T4 GPU) | Running Parler-TTS GPU model |

---

## Option 1: Deploy to Hugging Face Spaces (Recommended — 100% Free)

Hugging Face Spaces provides free hosting for Gradio apps with built-in HTTPS and automatic domain allocation.

### Step-by-Step:
1. Go to [huggingface.co/new-space](https://huggingface.co/new-space).
2. Set:
   - **Space Name:** `narrator-tts-studio` (or your choice)
   - **License:** `mit`
   - **Space SDK:** Select **Gradio**
   - **Space Hardware:** Select **Free (2 vCPU · 16 GB RAM)**
3. Push or upload this repository to your Space:
   ```bash
   git remote add space https://huggingface.co/spaces/<YOUR-USERNAME>/<YOUR-SPACE-NAME>
   git push space main
   ```
4. **Automatic Detection:**
   - Hugging Face automatically detects:
     - `app.py`: Entry point
     - `packages.txt`: Installs `ffmpeg`
     - `requirements.txt`: Installs Python libraries
5. Within 2 minutes, your Space will be building and live at:
   `https://huggingface.co/spaces/<YOUR-USERNAME>/<YOUR-SPACE-NAME>`

---

## Option 2: Deploy with Docker / Docker Compose

A production-ready `Dockerfile` and `docker-compose.yml` are included in the repository.

### Using Docker Compose (Simplest):
```bash
# Build and run container in background
docker compose up -d

# View live logs
docker compose logs -f

# Stop container
docker compose down
```
Access the studio at: `http://localhost:7860`

*All output files (`out/`) and chunk caches (`.cache_tts/`) are automatically mounted to your host folder and will persist across container restarts.*

### Building and Running Docker Manually:
```bash
# 1. Build image
docker build -t narrator-tts:latest .

# 2. Run container
docker run -d \
  --name narrator_app \
  -p 7860:7860 \
  -v $(pwd)/out:/app/out \
  -v $(pwd)/.cache_tts:/app/.cache_tts \
  narrator-tts:latest
```

---

## Option 3: Deploy to Render (Cloud Web Service)

1. Create a free account at [render.com](https://render.com).
2. Click **New +** → **Web Service**.
3. Connect your GitHub repository.
4. Configure settings:
   - **Name:** `narrator-tts`
   - **Environment:** `Docker` (Render automatically uses the included `Dockerfile`)
   - **Branch:** `main`
   - **Instance Type:** `Free` (or Starter for higher concurrency)
5. Add Environment Variables:
   - `PORT`: `10000` (Render will set this automatically)
   - `SERVER_NAME`: `0.0.0.0`
6. Click **Deploy Web Service**.

---

## Option 4: Deploy to Railway

1. Install Railway CLI or use [railway.app](https://railway.app).
2. Connect your GitHub repository or run:
   ```bash
   railway up
   ```
3. Railway automatically detects the `Dockerfile` and provisions the container.
4. In Railway project settings, generate a public domain (e.g. `narrator-production.up.railway.app`).

---

## Option 5: Self-Host on Linux VPS (Ubuntu / Debian) with Systemd

For hosting on a cloud VPS (DigitalOcean Droplet, AWS EC2, Hetzner, Linode):

1. **Install System Dependencies:**
   ```bash
   sudo apt update && sudo apt install -y python3-pip python3-venv ffmpeg git
   ```

2. **Clone & Setup Environment:**
   ```bash
   cd /opt
   sudo git clone https://github.com/your-username/narrator.git
   cd narrator
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Create a Systemd Service:**
   ```bash
   sudo nano /etc/systemd/system/narrator.service
   ```
   Paste the following:
   ```ini
   [Unit]
   Description=Narrator TTS Gradio Studio
   After=network.target

   [Service]
   Type=simple
   User=www-data
   WorkingDirectory=/opt/narrator
   Environment="PATH=/opt/narrator/venv/bin:/usr/bin"
   Environment="PORT=7860"
   Environment="SERVER_NAME=0.0.0.0"
   ExecStart=/opt/narrator/venv/bin/python app.py
   Restart=always
   RestartSec=5

   [Install]
   WantedBy=multi-user.target
   ```

4. **Enable & Start Service:**
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable narrator
   sudo systemctl start narrator
   sudo systemctl status narrator
   ```

5. *(Optional)* Setup Nginx Reverse Proxy with free SSL (Certbot):
   ```nginx
   server {
       server_name your-domain.com;

       location / {
           proxy_pass http://127.0.0.1:7860;
           proxy_http_version 1.1;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection "upgrade";
           proxy_set_header Host $host;
           proxy_read_timeout 86400;
       }
   }
   ```

---

## ⚙️ Environment Variables Reference

| Variable | Default | Description |
|---|---|---|
| `PORT` | `7860` | Network port for the web application (auto-detected on PaaS). |
| `SERVER_NAME` | `0.0.0.0` | Host interface to bind (`0.0.0.0` listens on all network interfaces). |
| `GRADIO_SHARE` | `false` | Set to `true` to generate a public 72-hour `gradio.live` tunnel link. |
| `GRADIO_ANALYTICS_ENABLED` | `False` | Disables telemetry requests for faster offline/sandbox startup. |

