Cobalt 미디어 다운로더 서비스를 시작/중지합니다.

시작:
```bash
cd cobalt && docker compose up -d
```

상태 확인:
```bash
cd cobalt && docker compose ps
```

로그 확인:
```bash
cd cobalt && docker compose logs -f --tail=50
```

중지:
```bash
cd cobalt && docker compose down
```
