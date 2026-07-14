import os
import pandas as pd
import requests
import json
import imgkit
import uuid
from datetime import datetime, timedelta, date, time
from dateutil.relativedelta import relativedelta
import time
import urllib.request

from utils.common_utils import parse_integer, round_corners
from configs import TMP_PATH
from configs import CSS_PATH
from configs import ENV, URL_PREFIX

ITEM_CATEGORY_MAP = {
    "22楼餐区冰箱": "冰箱",
    "22楼算法组办公区冰箱": "冰箱",
    "23楼餐区冰箱": "冰箱",
    "23楼快递收发区冰箱": "冰箱",
    "23楼吧台冰箱": "冰箱",
    "22楼餐区饮水机": "饮水机",
    "22楼算法组办公区饮水机": "饮水机",
    "23楼餐区饮水机": "饮水机",
    "23楼打印机旁饮水机": "饮水机",
    "23楼快递收发区饮水机": "饮水机",
    "23楼vip洗手间饮水机": "饮水机",
    "23楼进冬、冯绚团队办公区饮水机": "饮水机",
    "23楼小吧台饮水机": "饮水机",
    "22楼（生物实验室）打印机": "打印机",
    "23楼打印机": "打印机",
    "22楼男厕": "厕所",
    "22楼女厕": "厕所",
    "23楼男厕": "厕所",
    "23楼女厕": "厕所",
    "22楼的灯": "灯",
    "23楼的灯": "灯",
    "22楼的空调": "空调",
    "23楼的空调": "空调",
    "22楼的会议室屏幕": "会议室屏幕",
    "23楼的会议室屏幕": "会议室屏幕",
    "22楼的显示屏": "显示屏",
    "23楼的显示屏": "显示屏",
    "22楼餐区微波炉": "微波炉",
    "23楼餐区微波炉": "微波炉",
    "22楼餐区热水壶": "热水壶"
}

ITEM_CATEGORY_MAP_RECONSTRUCTED = {}

# 遍历转换后的字典
for item, category in ITEM_CATEGORY_MAP.items():
    # 使用 setdefault 方法，如果 category 键不存在，就创建一个空列表
    # 如果已存在，就返回已有的列表
    ITEM_CATEGORY_MAP_RECONSTRUCTED.setdefault(category, [])

    # 只有当 item 和 category 名称不同时，才将其添加回列表
    # 这可以确保像 "灯":[] 这样的项保持为空列表
    if item != category:
        ITEM_CATEGORY_MAP_RECONSTRUCTED[category].append(item)

def get_uncleared_items(item_list, item_category_map=None):
    if item_category_map is None:
        item_category_map = ITEM_CATEGORY_MAP
    if not item_list:
        item_list = []

    uncleared_items = []

    category_list = list(set(item_category_map.values()))

    for name in item_list:
        if name in category_list:
            uncleared_items.append(name)

    return uncleared_items

def repair(user_id, user_name, **kwargs):
    url = f"https://{URL_PREFIX}.unidt.com//meeting-room/wecom/sendMessage"
    now = datetime.now()
    formatted_time = now.strftime("%Y-%m-%d %H:%M")

    item_list = kwargs.get("item_list", [])
    remark = kwargs.get("remark", "无")

    if ENV == "prd":
        user_ids = ["yaojian", "hanzhenzhen"]
    else:
        user_ids = ["liujiang48", "zhangyiwen", "036647472827354848"]

    content_dict = {
        "cardType": "text_notice",
        "mainTitle": {
            "title": "设备报修申请通知",
            "desc": "您有一条新的设备报修申请，请及时联系报修人处理"
        },
        "horizontalContentList": [
            {
                "keyName": "报修设备",
                "value": "，".join(item_list) if item_list else "无"
            },
            {
                "keyName": "报修事由",
                "value": remark
            },
            {
                "type": "3",
                "keyName": "报修人",
                "value": user_name,
                "userid": user_id
            },
            {
                "keyName": "报修时间",
                "value": formatted_time
            }
        ]
    }

    payload = {
        "userIds": user_ids,
        "msgType": "template_card",
        "content": json.dumps(content_dict, ensure_ascii=False)
    }

    headers = {
        'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, json=payload)

    return response.json()


