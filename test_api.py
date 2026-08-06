import requests

BASE_URL = "http://127.0.0.1:8000/api/v1"

LOGIN_URL = BASE_URL + "/auth/login"
CREATE_TASK_URL = BASE_URL + "/tasks"
TASK_URL = BASE_URL + "/tasks"
PENDING_URL = BASE_URL + "/tasks/pending"
TEMPLATES_URL = BASE_URL + "/templates"
DEVICES_URL = BASE_URL + "/devices"


def headers(token):
    return {"Authorization": "Bearer " + token, "Content-Type": "application/json"}


def login():
    """登录，返回 access_token"""
    response = requests.post(LOGIN_URL, json={"username": "admin", "password": "admin@2024"})
    if response.status_code == 200:
        print("\nLOGIN SUCCESSFUL")
        access_token = response.json()["access_token"]
        print(access_token)
        return access_token
    else:
        print("LOGIN FAILED:", response.status_code, response.text)
        return None


def get_templates(token):
    """通过接口获取所有任务模板（用短编号 code，不是 UUID）"""
    response = requests.get(TEMPLATES_URL + "?page=1&page_size=100", headers=headers(token))
    if response.status_code == 200:
        data = response.json()
        print("\nTEMPLATES (total=%d)" % data["total"])
        for t in data["items"]:
            print("  编号: %s | 名称: %s | 场地: %s | 点位: %d" % (t["code"], t["name"], t.get("site_name"), t["step_count"]))
        return data["items"]
    else:
        print("GET TEMPLATES FAILED:", response.status_code, response.text)
        return []


def get_devices(token):
    """通过接口获取所有启用设备（用短编号 code，不是 UUID）"""
    response = requests.get(DEVICES_URL + "?page=1&page_size=100&is_enabled=true", headers=headers(token))
    if response.status_code == 200:
        data = response.json()
        print("\nDEVICES (total=%d)" % data["total"])
        for d in data["items"]:
            print("  编号: %s | 名称: %s | 场地: %s" % (d["code"], d["name"], d.get("site_name")))
        return data["items"]
    else:
        print("GET DEVICES FAILED:", response.status_code, response.text)
        return []


def create_task(token, template_code, device_codes, name="测试任务"):
    """创建任务：只创建「待领取」任务，不改任何状态。使用短编号（code）"""
    body = {
        "template_code": template_code,
        "device_codes": device_codes,
        "name": name,
        "status": "pending",
    }
    response = requests.post(CREATE_TASK_URL, headers=headers(token), json=body)
    if response.status_code == 201:
        task = response.json()
        print("\nCREATE TASK SUCCESSFUL")
        print("任务ID:", task["id"])
        print("任务编号:", task["task_no"])
        print("任务名称:", task["name"])
        print("状态:", task["status"])
        for st in task["subtasks"]:
            print("  阶段%d: %s | %s" % (st["seq"] + 1, st.get("device_name") or st.get("device_id"), st["status"]))
        return task
    else:
        print("CREATE TASK FAILED:", response.status_code, response.text)
        return None


def get_tasks(token, status=None):
    """获取任务列表，可按状态过滤: pending/claimed/running/completed/failed/cancelled"""
    url = TASK_URL + "?page=1&page_size=20"
    if status:
        url += "&status=" + status
    response = requests.get(url, headers=headers(token))
    if response.status_code == 200:
        data = response.json()
        print("\nTASK LIST (total=%d)" % data["total"])
        for t in data["items"]:
            print("  %s | %s | %s" % (t["task_no"], t["name"], t["status"]))
        return data["items"]
    else:
        print("GET TASKS FAILED:", response.status_code, response.text)
        return []


def get_task(token, task_id):
    """获取任务当前状态（详情）"""
    response = requests.get(TASK_URL + "/" + task_id, headers=headers(token))
    if response.status_code == 200:
        task = response.json()
        print("\nTASK DETAIL")
        print("  任务编号:", task["task_no"])
        print("  任务名称:", task["name"])
        print("  状态:", task["status"])
        for st in task["subtasks"]:
            print("  阶段%d: %s | %s" % (st["seq"] + 1, st.get("device_name") or st.get("device_id"), st["status"]))
        return task
    else:
        print("GET TASK FAILED:", response.status_code, response.text)
        return None


def get_pending(token, device_code):
    """设备轮询待领取任务（只查不改）"""
    response = requests.get(PENDING_URL + "?device_id=" + device_code, headers=headers(token))
    if response.status_code == 200:
        data = response.json()
        print("\nPENDING TASKS (total=%d)" % data["total"])
        for t in data["items"]:
            print("  %s | %s | %s" % (t["task_no"], t["name"], t["status"]))
        return data["items"]
    else:
        print("GET PENDING FAILED:", response.status_code, response.text)
        return []


# ===== 以下状态更新函数，仅在你需要时手动调用，脚本不会自动执行 =====

def claim(token, task_id, seq=0):
    """领取子任务（待领取 -> 已领取）"""
    return _update_subtask(token, task_id, seq, "claim")


def start(token, task_id, seq=0):
    """开始执行（已领取 -> 正在执行）"""
    return _update_subtask(token, task_id, seq, "start")


def complete(token, task_id, seq=0):
    """完成子任务"""
    return _update_subtask(token, task_id, seq, "complete")


def fail(token, task_id, seq=0, message="设备执行失败"):
    """上报失败"""
    url = TASK_URL + "/" + task_id + "/subtasks/" + str(seq) + "/fail?message=" + requests.utils.quote(message)
    response = requests.post(url, headers=headers(token))
    if response.status_code == 200:
        print("\nFAIL SUCCESSFUL -> 任务状态:", response.json()["status"])
    else:
        print("FAIL FAILED:", response.status_code, response.text)


def _update_subtask(token, task_id, seq, action):
    url = TASK_URL + "/" + task_id + "/subtasks/" + str(seq) + "/" + action
    response = requests.post(url, headers=headers(token))
    if response.status_code == 200:
        task = response.json()
        print("\n%s SUCCESSFUL -> 任务状态: %s" % (action.upper(), task["status"]))
        return task
    else:
        print("%s FAILED:" % action.upper(), response.status_code, response.text)
        return None


if __name__ == "__main__":
    token = login()
    if not token:
        exit(1)

    # ===== 模板/设备全部通过接口获取，不需要手动填任何 ID =====
    templates = get_templates(token)
    devices = get_devices(token)
    if not templates:
        print("没有可用模板，请先在 TMS 中创建任务模板")
        exit(1)
    if not devices:
        print("没有可用设备，请先在 TMS 中注册设备")
        exit(1)

    # 默认用第一个模板 + 第一个设备；可按需改成你想要的编号
    template_code = templates[0]["code"]
    device_codes = [devices[0]["code"]]
    print("\n使用模板编号: %s | 设备编号: %s" % (template_code, device_codes))

    # 只创建待领取任务，不执行、不改状态
    task = create_task(token, template_code, device_codes, name="接口测试-咖啡制作")
    if task:
        print("\n任务已创建，状态: 待领取 | 任务ID:", task["id"])