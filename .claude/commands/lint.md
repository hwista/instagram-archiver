ruff를 사용하여 린트 및 포맷 체크를 실행합니다.

린트 체크:
```bash
ruff check bot/ pipeline/ dashboard/
```

자동 수정:
```bash
ruff check --fix bot/ pipeline/ dashboard/
```

포맷 체크:
```bash
ruff format --check bot/ pipeline/ dashboard/
```

포맷 적용:
```bash
ruff format bot/ pipeline/ dashboard/
```
