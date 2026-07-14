import os
import pandas as pd
import requests
import json
import datetime
from datetime import datetime, timedelta, date, time

from utils.common_utils import parse_integer
from configs import URL_PREFIX, MAX_HEADCOUNT

class HTTPRequestError(Exception):
    pass

STATUS_MAP = {
    "PENDING": "正在审批",
    "RESERVED": "审批通过"
}

def get_date_based_on_time():
    now = datetime.now()
    today = date.today()
    eleven_am = time(11, 0)

    if now.time() > eleven_am:
        tomorrow = today + timedelta(days=1)
        return tomorrow
    else:
        return today

def get_reserved(dining_date=None, start_time="00:00:00", user_id="", user_name="", platform=""):
    url = f"https://{URL_PREFIX}.unidt.com/meeting-room/catering/reservation/list"

    today = date.today().strftime("%Y-%m-%d")
    if dining_date is None:
        dining_date = today

    if dining_date == "":
        full_start = f"{today} {start_time}"
        full_end = ""
    else:
        full_start = f"{dining_date} {start_time}"
        full_end = f"{dining_date} 23:59:59"

    if not platform:
        platform = "wecom"

    payload = json.dumps({
        "userPlatform": platform,
        "userId": "" if not user_id else user_id,
        "userName": "" if not user_name else user_name,
        "status": ["PENDING", "RESERVED"],
        "startTime": full_start,
        "endTime": full_end
    })
    print("dining payload: ", payload)
    headers = {
        'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    return response.json()

def get_dining_record(dining_date=None, user_id="", platform=""):

    today = date.today().strftime("%Y-%m-%d")
    if dining_date is None:
        dining_date = today

    try:
        records = get_reserved(dining_date=dining_date)
        data = records["data"]
        record_text = ""
        cur_date_people = 0
        for item in data:
            record_date = datetime.strptime(item["startTime"], '%Y-%m-%d %H:%M:%S').date().strftime('%Y-%m-%d')
            start_time = datetime.strptime(item["startTime"], '%Y-%m-%d %H:%M:%S').time().strftime('%H:%M:%S')
            num_people = item["numberOfPeople"]
            record_id = item["id"]
            record_user_id = item["userId"]
            user_name = item["userName"]
            department = item["userDepartmentName"]
            status = STATUS_MAP[item["status"]]
            remark = item["remark"]
            if record_date == dining_date:
                cur_date_people += num_people
            if record_user_id == user_id:
                record_text += f"- 预定记录id: {record_id} - 发起人: {user_name} -部门: {department} - 用餐人数：{num_people} - 用餐日期：{record_date} - 用餐时间：{start_time} - 审批状态：{status} - 备注：{remark}\n"

        available_headcount = MAX_HEADCOUNT - cur_date_people
        print("recourd text: \n", record_text)
        return record_text, available_headcount

    except Exception as e:
        raise e

def reserve_dining(user_id="", user_name="", **kwargs):
    url = f"https://{URL_PREFIX}.unidt.com/meeting-room/catering/reservation/create"

    headcount = parse_integer(kwargs.get("headcount", "0"))
    dining_date = kwargs.get("date", "")
    start_time = f"{dining_date} {kwargs.get('start_time', '00:00:00')}"

    payload = json.dumps({
      "numberOfPeople": headcount,
      "startTime": start_time,
      "userPlatform": "wecom",
      "userId": "test" if not user_id else user_id,
      "userName": "test" if not user_name else user_name,
      "remark": kwargs.get("remark", "")
    })
    headers = {
      'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    return response.json()
