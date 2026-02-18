전체 서비스를 Docker Compose로 배포합니다. 인자로 특정 서비스만 선택 배포 가능.

**전체 배포:**
```bash
cd /home/hwista/instagram-archiver && docker compose up -d --build
```

**선택 배포 ($ARGUMENTS 사용):**
```bash
cd /home/hwista/instagram-archiver && docker compose up -d --build $ARGUMENTS
```

예시:
- `/deploy` — 전체 서비스 빌드 + 배포
- `/deploy dashboard` — 대시보드만 재배포
- `/deploy bot dashboard` — Bot과 대시보드만 재배포

**배포 후 상태 확인:**
```bash
cd /home/hwista/instagram-archiver && docker compose ps
```

**서비스 목록:** cobalt-api, bot, dashboard, cloudflared
