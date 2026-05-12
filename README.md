# CoreDNS + NGINX + HAProxy — Local Demo

A minimal Docker experiment showing how DNS-based service discovery and HTTP load balancing work together — the same conceptual model used inside Kubernetes.

---

## What this experiment shows

```
curl api.service.local          curl api.db.local
        │                               │
        └──────────┬────────────────────┘
                   ▼ :80
              HAProxy                        ← simulates a cloud load balancer
             health-checks nginx every 2s
                   │
          ┌────────┴────────┐
          ▼                 ▼
       nginx1            nginx2              ← identical config, shared volume
          │                 │
          └────────┬────────┘
                   ▼ resolver 172.20.0.10
               CoreDNS                      ← internal DNS, two custom zones
          ┌────────┴────────┐
  service.local           db.local
  api → .11 / .12 / .13   api → .21 / .22 / .23
          │                         │
   api1  api2  api3          db1   db2   db3
```

**Key concepts demonstrated:**

| Layer | Component | Role |
|---|---|---|
| Entry point | HAProxy | Health-checked LB — instantly removes a dead NGINX |
| Routing | nginx1 / nginx2 | Virtual-host dispatch by `Host:` header |
| Discovery | CoreDNS | Round-robin A records, hot-reloadable zone files |
| Backends | api1–3 / db1–3 | Mock services that identify their type and hostname |

---

## Prerequisites

| Tool | Install |
|---|---|
| Docker Desktop | https://www.docker.com/products/docker-desktop |
| `curl` | pre-installed on macOS |
| `dig` | pre-installed on macOS (`dscacheutil` fallback: `brew install bind`) |
| `python3` | pre-installed on macOS |

---

## One-time setup

Add the two domains to your local hosts file so `curl api.service.local` resolves to localhost:

```bash
echo "127.0.0.1 api.service.local api.db.local" | sudo tee -a /etc/hosts
```

---

## Up

```bash
cd coredns-experiment
docker compose up -d --build
```

Expected output — all containers should reach `running`:

```
Container coredns   Started
Container api1      Started
Container api2      Started
Container api3      Started
Container db1       Started
Container db2       Started
Container db3       Started
Container nginx1    Started
Container nginx2    Started
Container haproxy   Started
```

Verify:

```bash
docker compose ps
```

---

## Demo script

Run each block in order for a guided walkthrough.

Open http://localhost:8404/stats to see HA Proxy Stats

### 1. Confirm DNS resolution

CoreDNS is exposed on UDP port 5454 on localhost. Query both zones directly:

```bash
# API zone — should return three A records (.11 / .12 / .13)
dig @127.0.0.1 -p 5454 api.service.local +short

# DB zone — should return three A records (.21 / .22 / .23)
dig @127.0.0.1 -p 5454 api.db.local +short
```

### 2. Curl both services

```bash
# API tier
curl api.service.local

# DB tier
curl api.db.local
```

Each response identifies the service type and the hostname of the backend container that answered.

### 3. Watch live traffic — ping API

Open a dedicated terminal and run:

```bash
while true; do
  result=$(curl -s api.service.local)
  host=$(echo "$result" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['hostname'])" 2>/dev/null || echo "ERROR")
  echo "$(date '+%H:%M:%S')  api  →  $host"
  sleep 0.5
done
```

### 4. Watch live traffic — ping DB

Open another terminal:

```bash
while true; do
  result=$(curl -s api.db.local)
  host=$(echo "$result" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['hostname'])" 2>/dev/null || echo "ERROR")
  echo "$(date '+%H:%M:%S')  db   →  $host"
  sleep 0.5
done
```

Leave both pings running for the next steps.

### 5. Tail CoreDNS logs

Open another terminal to watch CoreDNS resolve every incoming query in real time:

```bash
docker logs -f coredns
```

You will see one line per DNS query as NGINX re-resolves the upstream hostname every 5 seconds.

### 6. Simulate an NGINX failure

Stop nginx1 and watch the ping terminals — traffic should continue uninterrupted (HAProxy detects the failure within ~4s and drains nginx1):

```bash
docker stop nginx1
```

Bring it back:

```bash
docker start nginx1
```

HAProxy re-adds nginx1 after a single successful health check (≈2s).

### 7. HAProxy stats dashboard

Open in your browser:

```
http://localhost:8404/stats
```

Shows live server state — green when healthy, red when down. Refresh rate is 3s.

---

## Stopping and starting NGINX instances

```bash
# Stop one instance
docker stop nginx1
docker stop nginx2

# Start it back
docker start nginx1
docker start nginx2

# Restart (reload config)
docker restart nginx1
docker restart nginx2
```

---

## Down

```bash
docker compose down
```

To also remove built images:

```bash
docker compose down --rmi local
```

---

## File structure

```
coredns-experiment/
├── docker-compose.yml
├── api/
│   ├── Dockerfile
│   └── app.py              # mock service — reads SERVICE_TYPE env var
├── coredns/
│   ├── Corefile            # CoreDNS config — two zones + upstream forwarder
│   ├── db.service.local    # zone file: api.service.local → api1/api2/api3
│   └── db.db.local         # zone file: api.db.local → db1/db2/db3
├── nginx/
│   └── nginx.conf          # virtual host config — shared by nginx1 and nginx2
├── haproxy/
│   └── haproxy.cfg         # health-checked pool of both NGINX instances
└── diagram.html            # visual architecture diagram
```

---

## IP map

| Container | IP | Port |
|---|---|---|
| CoreDNS | 172.20.0.10 | 53/udp (host: 5454) |
| api1 | 172.20.0.11 | 8080 |
| api2 | 172.20.0.12 | 8080 |
| api3 | 172.20.0.13 | 8080 |
| db1 | 172.20.0.21 | 8080 |
| db2 | 172.20.0.22 | 8080 |
| db3 | 172.20.0.23 | 8080 |
| nginx1 | 172.20.0.30 | 80 (internal only) |
| nginx2 | 172.20.0.31 | 80 (internal only) |
| HAProxy | dynamic | 80 (host), 8404 (stats) |
