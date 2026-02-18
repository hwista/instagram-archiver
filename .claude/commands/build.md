Bot, Pipeline, Dashboard Docker 이미지를 빌드합니다.

```bash
docker build -t archiver-bot ./bot
docker build -t archiver-pipeline ./pipeline
docker build -t archiver-dashboard ./dashboard
```

빌드 완료 후 이미지 목록을 확인합니다:

```bash
docker images | grep archiver
```
