Dashboard와 Cloudflare Tunnel을 관리합니다.

**시작 (빌드 포함):**
```bash
cd /home/hwista/instagram-archiver && docker compose up -d --build dashboard cloudflared
```

**중지:**
```bash
cd /home/hwista/instagram-archiver && docker compose stop dashboard cloudflared
```

**로그 확인:**
```bash
cd /home/hwista/instagram-archiver && docker compose logs -f --tail=50 dashboard
```

**상태 확인:**
```bash
cd /home/hwista/instagram-archiver && docker compose ps dashboard cloudflared
```

접속 URL: `https://archiver.hwista.com?token=DASHBOARD_SECRET`
