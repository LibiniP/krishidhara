# Deploying KrishiDhara (Docker + GitHub Actions)

**How it works:** you push code to GitHub. GitHub Actions tests it, builds two Docker images (backend, frontend),
stores them in GitHub Container Registry (GHCR), then logs into your cloud server and restarts the app with the new images.
Caddy (a small web server in Docker) gives you free HTTPS. HTTPS is required for push notifications on phones.

## 0. Try it on your own computer first
    docker compose up --build
Frontend http://localhost:3000, backend http://localhost:8000/docs. Put your API keys in `backend/.env` first.

## 1. Get a cloud server (one time)
Any provider works (AWS EC2, Azure VM, Google Cloud VM, DigitalOcean, Oracle Cloud free tier).
- Ubuntu 22.04 or 24.04, 2 GB RAM or more, a public IP.
- Open ports **22, 80, 443** in the provider's firewall / security group.
- Install Docker on it:  `curl -fsSL https://get.docker.com | sh`  then  `sudo usermod -aG docker $USER`  (log out and in again).

### A cheap path for students (suggested)
- **Server:** Azure for Students (use your Amrita email, no card needed), AWS Free Tier, or Oracle Cloud Always Free. A VM with Ubuntu 24.04,
  2 vCPU / 4 GB RAM is comfortable (the Next.js and ML images are not tiny); 2 GB can work but builds happen on GitHub, not on the VM.
- **Names:** two free DuckDNS names, for example `krishidhara.duckdns.org` and `krishidhara-api.duckdns.org`, both pointing to the VM's public IP.
- **Firewall:** open 22, 80, 443 only. Never open 5432 (the database is not published in docker-compose.prod.yml, keep it that way).

## 2. Two DNS names (one time)
Make two "A records" pointing to the server's IP, for example:
`krishidhara.yourdomain.com` and `api.krishidhara.yourdomain.com`.
(No domain? Free names from duckdns.org work. Caddy needs real names to create HTTPS certificates.)

## 3. Create the secrets file on the server (one time)
    mkdir -p ~/krishidhara && cd ~/krishidhara
    nano .env        # paste the contents of .env.example from this repo, then fill every value
Generate the push keys on your computer with `python backend/scripts/generate_vapid.py` and paste the 3 lines into `.env`.

## 4. GitHub settings (one time)
Repository -> Settings -> Secrets and variables -> Actions -> New repository secret:

| Secret | Value |
|---|---|
| `SSH_HOST` | server IP |
| `SSH_USER` | e.g. `ubuntu` |
| `SSH_KEY` | the private key (whole text) that can log in to the server |
| `PROD_API_URL` | `https://api.krishidhara.yourdomain.com` (this is baked into the frontend image) |

Also: Settings -> Actions -> General -> Workflow permissions -> **Read and write**.
Optional: Settings -> Environments -> create `production` (you can require approval before each deploy).

## 5. Deploy
Push or merge to `main`. Watch it in the **Actions** tab: `test` -> `build-and-push` -> `deploy`.
Open `https://krishidhara.yourdomain.com`.

## Everyday commands on the server
    cd ~/krishidhara
    docker compose -f docker-compose.prod.yml ps
    docker compose -f docker-compose.prod.yml logs -f backend
    docker compose -f docker-compose.prod.yml pull && docker compose -f docker-compose.prod.yml up -d   # manual update

## Notes
- The database image is TimescaleDB (PostgreSQL 16 with a time-series extension). `sensor_readings` becomes a hypertable on the first start. See TIMESCALE_MIGRATION.md.
- To move your local data to the server: take a dump on your computer (TIMESCALE_MIGRATION.md step 1), `scp krishi.dump` to the server, start only the database there (`docker compose -f docker-compose.prod.yml up -d database`), then `docker compose -f docker-compose.prod.yml exec -T database pg_restore -U krishi_user -d krishidhara --no-owner --clean --if-exists < krishi.dump`.
- After the first deploy, check: `https://<your API name>/health`, log in on `https://<your app name>`, allow notifications (HTTPS makes push work), and run Check now.
- Tables are created automatically on start. There is no migration tool, so a **new column on an old table** needs a manual `ALTER TABLE`.
- The database lives in the Docker volume `timescale_data`. Back it up: `docker compose -f docker-compose.prod.yml exec database pg_dump -U krishi_user krishidhara > backup.sql`
- The model file `backend/app/ml_models/irrigation_model.joblib` must be committed to git, or the image will not contain it.
- If you change `PROD_API_URL`, re-run the deploy so the frontend image is rebuilt with it.
