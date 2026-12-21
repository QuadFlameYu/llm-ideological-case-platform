"""端到端冒烟：覆盖账号权限、案例全生命周期、AI 流式、导入导出、管理后台。

运行前启动后端：
    cd backend && .venv/Scripts/python -m uvicorn app.main:app --port 8000
然后：
    backend/.venv/Scripts/python scripts/e2e_smoke.py
"""

import json
import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
PASSWORD = "Demo1234"
SUFFIX = uuid.uuid4().hex[:6]
fails: list[str] = []


def check(name: str, ok: bool, detail="") -> None:
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f" :: {detail}"))
    if not ok:
        fails.append(name)


def login(client: httpx.Client, username: str, password: str = PASSWORD) -> dict:
    return client.post(f"{BASE}/auth/login", json={"username": username, "password": password}).json()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def sse_events(client: httpx.Client, path: str, headers: dict, body: dict) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    with client.stream("POST", f"{BASE}{path}", headers=headers, json=body) as response:
        check(f"{path} HTTP 200", response.status_code == 200, response.status_code)
        event = None
        for line in response.iter_lines():
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:") and event:
                events.append((event, json.loads(line[5:].strip())))
                event = None
    return events


def main() -> None:
    with httpx.Client(timeout=120) as client:
        for _ in range(20):
            try:
                if client.get(f"{BASE}/health").status_code == 200:
                    break
            except Exception:
                time.sleep(1)

        admin_body = login(client, "admin01")
        teacher_body = login(client, "teacher01")
        student_body = login(client, "student01")
        check("三个角色登录", all(b.get("code") == 0 for b in (admin_body, teacher_body, student_body)))
        admin = auth(admin_body["data"]["token"])
        teacher = auth(teacher_body["data"]["token"])
        student = auth(student_body["data"]["token"])

        bad = client.post(f"{BASE}/auth/login", json={"username": "student01", "password": "wrong-password"})
        check("错误密码 401/2000", bad.status_code == 401 and bad.json()["code"] == 2000)

        cases = client.get(f"{BASE}/cases", headers=student).json()
        check("公开列表仅已发布", cases["code"] == 0 and cases["data"]["total"] > 0 and all(r["review_status"] == "published" for r in cases["data"]["records"]))
        check("排序白名单校验", client.get(f"{BASE}/cases", headers=student, params={"sort": "evil,desc"}).json()["code"] == 1002)
        check("分类非法 1002", client.get(f"{BASE}/cases", headers=student, params={"category": "非法"}).json()["code"] == 1002)

        tags = client.get(f"{BASE}/tags", headers=student).json()["data"]["items"]
        profs = client.get(f"{BASE}/professions", headers=student).json()["data"]["items"]
        check("标签树与专业字典", len(tags) >= 18 and len(profs) > 50 and "children" in tags[0])
        check("标签+专业筛选", client.get(f"{BASE}/cases", headers=student, params={"tag_ids": tags[0]["id"], "profession": "软件工程"}).json()["code"] == 0)

        detail = client.get(f"{BASE}/cases/case_001", headers=student).json()
        check("案例详情", detail["code"] == 0 and detail["data"]["title"])
        check("收藏", client.post(f"{BASE}/cases/case_001/favorite", headers=student).json()["data"]["favorited"] is True)
        check("我的收藏", any(x["id"] == "case_001" for x in client.get(f"{BASE}/users/me/favorites", headers=student).json()["data"]["records"]))
        check("取消收藏", client.delete(f"{BASE}/cases/case_001/favorite", headers=student).json()["data"]["favorited"] is False)

        home = client.get(f"{BASE}/home/index-data", headers=student).json()["data"]
        check("首页数据", home["total_cases"] > 0 and len(home["hot_cases"]) == 6)

        check("学生导出 403", client.get(f"{BASE}/cases/case_001/export", headers=student).status_code == 403)
        docx = client.get(f"{BASE}/cases/case_001/export", headers=teacher)
        check("教师导出 Word", docx.status_code == 200 and docx.content[:2] == b"PK")
        check("学生不可新建", client.post(f"{BASE}/cases", headers=student, json={"title": "x"}).status_code == 403)

        title = f"冒烟案例{SUFFIX}"
        created = client.post(
            f"{BASE}/cases",
            headers=teacher,
            json={
                "title": title,
                "category": "行业案例",
                "source": "冒烟测试",
                "source_url": "https://example.com/smoke",
                "background": "这是用于端到端冒烟测试的案例背景描述文本。",
                "process": "这是端到端冒烟测试案例的实施过程描述，长度满足二十个字符以上的要求。",
                "result": "冒烟测试成果良好。",
                "teaching_value": "本案例适用于软件工程相关课程的教学实践环节。",
                "keywords": ["冒烟"],
                "professional_knowledge": ["软件测试"],
                "profession": ["软件工程"],
                "ideological_elements": ["工匠精神"],
            },
        ).json()
        check("教师新建草稿", created["code"] == 0 and created["data"]["review_status"] == "draft", created)
        case_id = created["data"]["id"]

        check("草稿编辑", client.patch(f"{BASE}/cases/{case_id}", headers=teacher, json={"title": f"{title}（修订）"}).json()["code"] == 0)
        check("禁止修改 source_type", client.patch(f"{BASE}/cases/{case_id}", headers=teacher, json={"source_type": "ai"}).json()["code"] == 4000)
        check("提交待审核", client.post(f"{BASE}/cases/{case_id}/submit", headers=teacher).json()["data"]["review_status"] == "pending")
        check("重复提交被拒", client.post(f"{BASE}/cases/{case_id}/submit", headers=teacher).json()["code"] == 4000)
        check("待审核对学生隐藏", client.get(f"{BASE}/cases/{case_id}", headers=student).status_code == 404)
        check("审核队列包含新案例", any(r["id"] == case_id for r in client.get(f"{BASE}/admin/reviews", headers=admin, params={"keyword": title}).json()["data"]["records"]))
        check("缺原文不能通过", client.post(f"{BASE}/admin/cases/{case_id}/review", headers=admin, json={"result": "approved"}).json()["code"] == 4001)
        check("需补充", client.post(f"{BASE}/admin/cases/{case_id}/review", headers=admin, json={"result": "needs_supplement", "opinion": "请补充原文文件"}).json()["data"]["review_status"] == "needs_supplement")
        check("补原文", client.patch(f"{BASE}/cases/{case_id}", headers=teacher, json={"content": "https://example.com/smoke.pdf"}).json()["code"] == 0)
        check("再次提交", client.post(f"{BASE}/cases/{case_id}/submit", headers=teacher).json()["data"]["review_status"] == "pending")
        check("审核通过", client.post(f"{BASE}/admin/cases/{case_id}/review", headers=admin, json={"result": "approved", "opinion": "同意"}).json()["data"]["review_status"] == "published")
        check("发布后学生可见", client.get(f"{BASE}/cases/{case_id}", headers=student).json()["data"]["review_status"] == "published")
        check("发起修订", client.post(f"{BASE}/cases/{case_id}/revise", headers=teacher).json()["data"]["review_status"] == "draft")
        check("修订期间旧版对外", client.get(f"{BASE}/cases/{case_id}", headers=student).json()["data"]["review_status"] == "published")
        client.patch(f"{BASE}/cases/{case_id}", headers=teacher, json={"title": f"{title}（第二版）"})
        client.post(f"{BASE}/cases/{case_id}/submit", headers=teacher)
        check("修订审核通过", client.post(f"{BASE}/admin/cases/{case_id}/review", headers=admin, json={"result": "approved"}).json()["data"]["review_status"] == "published")
        revised = client.get(f"{BASE}/cases/{case_id}", headers=student).json()["data"]
        check("修订覆盖旧版", revised["title"].endswith("（第二版）") and revised["revision_no"] == 2)
        check("下线", client.post(f"{BASE}/admin/cases/{case_id}/offline", headers=admin, json={"reason": "冒烟下线"}).json()["data"]["review_status"] == "offline")
        stub = client.get(f"{BASE}/cases/{case_id}", headers=student).json()["data"]
        check("已下线对学生仅提示", stub["review_status"] == "offline" and not stub["background"])
        client.post(f"{BASE}/cases/{case_id}/revise", headers=teacher)
        client.post(f"{BASE}/cases/{case_id}/submit", headers=teacher)
        batch = client.post(f"{BASE}/admin/reviews/batch", headers=admin, json={"ids": [case_id], "result": "rejected", "opinion": "批量驳回"}).json()["data"]
        check("批量审核驳回", batch["succeeded"] == 1 and batch["results"][0]["review_status"] == "rejected")
        check("删除驳回草稿", client.delete(f"{BASE}/cases/{case_id}", headers=teacher).json()["code"] == 0)

        csv_text = (
            "title,category,source,source_url,publish_date,collect_date,profession,keywords,background,content,process,result,professional_knowledge,ideological_elements,teaching_value,version\n"
            f"导入案例{SUFFIX},行业案例,冒烟来源,https://example.com/import,20260101,20260101,软件工程,导入;测试,这是用于导入冒烟测试的案例背景描述文本。,https://example.com/import.pdf,这是导入冒烟测试案例的实施过程描述内容，长度足够通过校验。,导入冒烟测试成果良好。,软件测试,工匠精神,本案例适用于软件工程课程的教学实践环节。,V1.1\n"
            "坏行,行业案例,冒烟来源,,20260101,20260101,,,,,,,,,,V1.1\n"
        ).encode("utf-8")
        files = {"file": ("smoke.csv", csv_text, "text/csv")}
        dry = client.post(f"{BASE}/admin/cases/import", headers=admin, data={"dry_run": "true", "origin": "manual"}, files=files).json()["data"]
        check("导入预检", dry["succeeded"] == 1 and dry["failed"] == 1, dry)
        real = client.post(f"{BASE}/admin/cases/import", headers=admin, data={"dry_run": "false", "origin": "manual"}, files=files).json()["data"]
        check("人工导入进入待审核", real["succeeded"] == 1 and real["failed"] == 1, real)
        queue = client.get(f"{BASE}/admin/reviews", headers=admin, params={"keyword": f"导入案例{SUFFIX}"}).json()["data"]["records"]
        if queue:
            imported_id = queue[0]["id"]
            client.post(f"{BASE}/admin/reviews/batch", headers=admin, json={"ids": [imported_id], "result": "rejected", "opinion": "冒烟清理"})
            client.delete(f"{BASE}/cases/{imported_id}", headers=admin)
        csv_resp = client.get(f"{BASE}/admin/cases/export", headers=admin)
        check("管理员导出 CSV", csv_resp.status_code == 200 and b"id,title,category" in csv_resp.content[:60])

        username = f"smoke_{SUFFIX}"
        created_user = client.post(f"{BASE}/users", headers=admin, json={"username": username, "nickname": "冒烟用户", "password": "Passw0rd1", "role": "student"}).json()
        check("创建账号", created_user["code"] == 0, created_user)
        uid = created_user["data"]["id"]
        check("调整角色", client.patch(f"{BASE}/users/{uid}", headers=admin, json={"role": "teacher"}).json()["data"]["role"] == "teacher")
        check("冻结账号", client.patch(f"{BASE}/users/{uid}", headers=admin, json={"status": "frozen"}).json()["data"]["status"] == "frozen")
        frozen = client.post(f"{BASE}/auth/login", json={"username": username, "password": "Passw0rd1"})
        check("冻结账号无法登录", frozen.status_code == 403 and frozen.json()["code"] == 2002)
        client.patch(f"{BASE}/users/{uid}", headers=admin, json={"status": "active"})
        temp = client.post(f"{BASE}/users/{uid}/reset-password", headers=admin).json()["data"]["temporary_password"]
        temp_login = login(client, username, temp)
        check("重置密码后须改密", temp_login["data"]["user"]["must_change_password"] is True)
        temp_headers = auth(temp_login["data"]["token"])
        check("改密前其他接口被拦", client.get(f"{BASE}/cases", headers=temp_headers).json()["code"] == 4000)
        check("修改临时密码", client.put(f"{BASE}/users/me/password", headers=temp_headers, json={"old_password": temp, "new_password": "NewPassw0rd"}).json()["code"] == 0)

        logs = client.get(f"{BASE}/audit-logs", headers=admin, params={"page": 1, "size": 5}).json()
        check("操作日志", logs["code"] == 0 and logs["data"]["total"] > 0)

        tag_name = f"冒烟标签{SUFFIX}"
        tag = client.post(f"{BASE}/admin/tags", headers=admin, json={"name": tag_name, "level": 1}).json()
        check("新增标签", tag["code"] == 0, tag)
        check("停用标签", client.patch(f"{BASE}/admin/tags/{tag['data']['id']}", headers=admin, json={"is_active": False}).json()["data"]["is_active"] is False)
        prof_name = f"冒烟专业{SUFFIX}"
        prof = client.post(f"{BASE}/admin/professions", headers=admin, json={"name": prof_name}).json()
        check("新增专业", prof["code"] == 0, prof)
        client.patch(f"{BASE}/admin/professions/{prof['data']['id']}", headers=admin, json={"is_active": False})

        stats = client.get(f"{BASE}/admin/statistics/home", headers=admin).json()["data"]
        check("平台统计", stats["total_users"] >= 8 and len(stats["source_distribution"]) == 4 and stats["total_cases"] > 0)

        generate_events = sse_events(
            client,
            "/ai/generate",
            teacher,
            {"ideological_elements": ["科技自立自强"], "profession": ["软件工程"], "keywords": ["北斗"]},
        )
        names = [event for event, _ in generate_events]
        check("AI 生成事件序列", "progress" in names and "content" in names and "evaluation" in names and "done" in names, names[:20])
        record_ids = [data.get("record_id") for event, data in generate_events if event == "done" and data.get("record_id")]
        if record_ids:
            record = client.get(f"{BASE}/ai/records/{record_ids[0]}", headers=teacher).json()
            check("生成记录详情", record["code"] == 0 and record["data"]["result"]["content"])
            check("删除生成记录", client.delete(f"{BASE}/ai/records/{record_ids[0]}", headers=teacher).json()["code"] == 0)

        check("学生不可生成", client.post(f"{BASE}/ai/generate", headers=student, json={"ideological_elements": ["科技自立自强"], "profession": ["软件工程"]}).status_code == 403)
        ask_events = sse_events(client, "/ai/ask/case_001", student, {"question": "该案例体现了哪些思政元素？"})
        ask_names = [event for event, _ in ask_events]
        check("AI 问答事件序列", "references" in ask_names and "content" in ask_names and "done" in ask_names, ask_names[:20])
        asks = client.get(f"{BASE}/users/me/ask-records", headers=student).json()["data"]
        check("问答记录", asks["total"] >= 1)

    print("\n冒烟结束，失败数：", len(fails), fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
