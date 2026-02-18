Pipeline을 실행하여 pending 상태의 콘텐츠를 처리합니다.

로컬 실행:
```bash
cd pipeline && python main.py
```

Docker 실행:
```bash
docker run --rm --env-file pipeline/.env --name archiver-pipeline archiver-pipeline
```
