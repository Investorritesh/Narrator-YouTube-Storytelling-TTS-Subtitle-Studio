# 🚀 Deployment Guide for KathaVox Studio

> **By DevRitesh**

This guide explains how to deploy **KathaVox Studio** across cloud platforms and container environments.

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
   - **Space Name:** `kathavox-studio` (or your choice)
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
     - `packages.txt`: Installs `ffmpeg`, `espeak-ng`, and `libespeak1`
     - `requirements.txt`: Installs Python libraries (`edge-tts`, `kokoro-onnx`, `gTTS`, `pyttsx3`, `gradio`, `pydub`)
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

## Option 3: Deploy with Render (Backend) + Vercel (Frontend)

> **Why Render + Vercel?**
> - **Render** runs the full Python + `ffmpeg` + `espeak-ng` + Kokoro-82M + Edge-TTS + Gradio backend (`Dockerfile` + `render.yaml`).
> - **Vercel** has a 250 MB serverless bundle limit and does not include system `ffmpeg` / `espeak-ng` binaries or long-running Gradio WebSockets. Instead, Vercel hosts the lightweight branded studio portal (`vercel_site/` via `vercel.json`) on a fast global CDN (e.g. `https://kathavox-studio.vercel.app`) that connects seamlessly to your Render backend.

### Step A: Deploy Backend to Render (using `render.yaml` or Docker)
1. Push your code to GitHub (`git push origin main`).
2. Log in to [render.com](https://render.com).
3. **Recommended (Blueprint):** Click **New +** → **Blueprint**, select your GitHub repository — Render automatically reads `render.yaml` and deploys the `kathavox-studio` Docker service!
   *(Or manually: **New +** → **Web Service** → Connect GitHub repo → Environment: **Docker** → Instance Type: **Free**).*
4. Wait ~3–5 minutes for the Docker build to finish. Copy your live Render URL, e.g.:
   `https://kathavox-studio.onrender.com`

### Step B: Deploy Frontend Portal to Vercel
1. *(Optional, for auto-connect for all visitors)* Open `vercel_site/config.js` and set your Render URL:
   ```js
   window.KATHAVOX_BACKEND_URL = "https://kathavox-studio.onrender.com";
   ```
   Then commit and push to GitHub. *(Or leave it blank and enter the URL in the browser UI — it saves automatically in `localStorage`.)*
2. Go to [vercel.com/new](https://vercel.com/new) and import your GitHub repository.
3. Keep **Framework Preset:** `Other` (Vercel automatically reads `vercel.json` and deploys `vercel_site/`).
4. Click **Deploy**! Within ~15 seconds, your Vercel URL (e.g. `https://kathavox-studio.vercel.app`) will be live and connected to Render.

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
   sudo apt update && sudo apt install -y python3-pip python3-venv ffmpeg espeak-ng libespeak1 git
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

---

**By DevRitesh**

