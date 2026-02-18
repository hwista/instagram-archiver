"""Notion 다이제스트 DB 생성 + .env 업데이트 스크립트."""

import os

import httpx
from dotenv import load_dotenv
from notion_client import Client as NotionClient

load_dotenv()

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
NOTION_DATABASE_ID = os.environ["NOTION_DATABASE_ID"]

_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}

_DIGEST_PROPERTIES = {
    "Name": {"name": "제목", "title": {}},
    "기간": {"date": {}},
    "카테고리": {
        "select": {
            "options": [
                {"name": "개발", "color": "blue"},
                {"name": "마케팅", "color": "red"},
                {"name": "디자인", "color": "purple"},
                {"name": "비즈니스", "color": "green"},
                {"name": "생산성", "color": "yellow"},
                {"name": "기타", "color": "gray"},
            ]
        }
    },
    "테마": {"rich_text": {}},
    "포함 항목 수": {"number": {"format": "number"}},
    "태그": {"multi_select": {"options": []}},
    "생성일": {"date": {}},
}


def main():
    notion = NotionClient(auth=NOTION_TOKEN)

    # 1) 기존 DB의 parent 조회
    existing_db = notion.databases.retrieve(database_id=NOTION_DATABASE_ID)
    parent = existing_db["parent"]
    print(f"기존 DB parent: {parent}")

    # 2) 다이제스트 DB 생성
    new_db = notion.databases.create(
        parent=parent,
        title=[{"type": "text", "text": {"content": "다이제스트"}}],
        properties={"제목": {"title": {}}},
    )
    new_db_id = new_db["id"]
    print(f"다이제스트 DB 생성: {new_db_id}")

    # 3) PATCH로 properties 설정 (notion-client가 생성 시 properties를 제대로 반영하지 않는 문제 우회)
    resp = httpx.patch(
        f"https://api.notion.com/v1/databases/{new_db_id}",
        headers=_HEADERS,
        json={"properties": _DIGEST_PROPERTIES},
    )
    resp.raise_for_status()
    print("Properties 설정 완료")

    # 4) .env 파일 업데이트
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    with open(env_path, "r") as f:
        content = f.read()

    if "NOTION_DIGEST_DATABASE_ID" in content:
        lines = content.splitlines()
        new_lines = []
        for line in lines:
            if line.startswith("NOTION_DIGEST_DATABASE_ID="):
                new_lines.append(f"NOTION_DIGEST_DATABASE_ID={new_db_id}")
            else:
                new_lines.append(line)
        content = "\n".join(new_lines) + "\n"
    else:
        content += f"NOTION_DIGEST_DATABASE_ID={new_db_id}\n"

    with open(env_path, "w") as f:
        f.write(content)

    print(f".env 업데이트: NOTION_DIGEST_DATABASE_ID={new_db_id}")

    # .env.example도 업데이트
    example_path = os.path.join(os.path.dirname(__file__), ".env.example")
    if os.path.exists(example_path):
        with open(example_path, "r") as f:
            example_content = f.read()
        if "NOTION_DIGEST_DATABASE_ID" not in example_content:
            example_content += "NOTION_DIGEST_DATABASE_ID=\n"
            with open(example_path, "w") as f:
                f.write(example_content)
            print(".env.example 업데이트 완료")

    return new_db_id


if __name__ == "__main__":
    main()
