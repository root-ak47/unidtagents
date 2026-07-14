import requests
import time
import os
import json
import pandas as pd
import imgkit
import uuid
import copy
from datetime import datetime, timedelta, date
from .tos_utils import TosClient
from utils.common_utils import parse_integer, round_corners
from utils.html_utils import reformat_html

from extra.unidt_knowledge import MEETING_ROOM_ID_MAP, MEETING_ROOM_ID_NEW, MEETING_ROOM_FLOOR_MAP
from configs import TMP_PATH, CSS_PATH, URL_PREFIX, ENV

if ENV in ["meeting", "prd"]:
    MEETING_ROOM_ID_MAP = MEETING_ROOM_ID_NEW
    WIDTH = 2560
    CORP_W = 1040
else:
    WIDTH = 1024
    CORP_W = 800

tos_client = TosClient()

def round_to_previous_half_hour(time_str):
    # 处理 "24:00:00" 特殊情况
    if time_str == "24:00:00":
        return "22:30:00"
    else:
        # 将时间字符串转换为datetime对象
        time_format = "%H:%M:%S"
        dt = datetime.strptime(time_str, time_format)

    # 定义阈值时间 07:30:00 和 22:30:00
    threshold_time_start = datetime.strptime("07:30:00", time_format).time()
    threshold_time_end = datetime.strptime("22:30:00", time_format).time()

    # 如果输入时间早于 07:30:00，则返回 07:30:00
    if dt.time() < threshold_time_start:
        return "07:30:00"

    # 如果输入时间晚于 22:30:00，则返回 22:30:00
    if dt.time() > threshold_time_end:
        return "22:30:00"

    # 计算分钟数和秒数需要调整多少以回到最近的上一个半小时点（0或30分钟）
    minutes_adjustment = dt.minute % 30  # 分钟数调整值
    seconds_adjustment = dt.second  # 秒数调整值

    # 如果当前时间已经是半小时的倍数且秒数为0，则无需调整
    if minutes_adjustment == 0 and seconds_adjustment == 0:
        return dt.strftime(time_format)

    # 创建timedelta对象表示需要回退的时间
    delta = timedelta(minutes=minutes_adjustment, seconds=seconds_adjustment)
    rounded_time = dt - delta

    # 返回格式化后的时间字符串
    return rounded_time.strftime(time_format)


def round_to_half_hour_later(time_str):
    # 处理 "24:00:00" 特殊情况
    if time_str == "24:00:00":
        return "22:30:00"
    else:
        # 将时间字符串转换为datetime对象
        time_format = "%H:%M:%S"
        dt = datetime.strptime(time_str, time_format)

    # 定义阈值时间 07:30:00 和 22:30:00
    threshold_time_start = datetime.strptime("07:30:00", time_format).time()
    threshold_time_end = datetime.strptime("22:30:00", time_format).time()

    # 如果输入时间早于 07:30:00，则返回 07:30:00
    if dt.time() < threshold_time_start:
        return "07:30:00"

    # 如果输入时间晚于 22:30:00，则返回 22:30:00
    if dt.time() > threshold_time_end:
        return "22:30:00"

    # 计算到达下一个半小时点（0或30分钟）所需的分钟数
    minutes_rounded = (30 - (dt.minute % 30)) % 30
    if minutes_rounded > 0 or dt.second > 0:
        # 如果不是正好在半小时点，则需要前进到下一个半小时点
        delta = timedelta(minutes=minutes_rounded, seconds=-dt.second)
    else:
        # 如果已经在半小时点上，则无需调整
        delta = timedelta(0)

    # 添加所需的时间间隔以达到下一个半小时点
    rounded_time = dt + delta

    # 返回格式化后的时间字符串
    return rounded_time.strftime(time_format)


def reserve(user_id="", user_name="", **kwargs):
    url = f"https://{URL_PREFIX}.unidt.com/meeting-room/meeting-room/reservation/create"

    room_name = kwargs.get("meeting_room", "")
    meeting_date = kwargs.get("date", "")
    start_time = f"{meeting_date} {kwargs.get('start_time', '00:00:00')}"
    end_time = f"{meeting_date} {kwargs.get('end_time', '00:00:00')}"

    payload = json.dumps({
      "meetingRoomId": MEETING_ROOM_ID_MAP.get(room_name, ""),
      "startTime": start_time,
      "endTime": end_time,
      "userPlatform": "agent" if not (user_id and user_name) else "wecom",
      "userId": "test" if not user_id else user_id,
      "userName": "test" if not user_name else user_name
    })
    headers = {
      'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    return response.json()


def create_meeting_room_df():
    # 创建时间段列表，从07:30到22:00（晚上10点），每半小时一个时间段
    times = pd.date_range(start='2025-03-25 07:30:00', end='2025-03-25 22:00:00', freq='30min').time
    time_intervals = [f'{t.strftime("%H:%M")} - {(datetime.combine(datetime.today(), t) + timedelta(minutes=30)).strftime("%H:%M")}' for t in times]

    # 初始化dataframe，列是时间间隔，行是会议室名称，并用空格替换NaN
    df = pd.DataFrame(columns=time_intervals, index=list(MEETING_ROOM_ID_MAP.keys())).fillna('')

    return df


def book_meeting_rooms(df, bookings):
    """
    根据提供的多个预定信息标记dataframe中的相应时间段为预定人名字
    :param df: 输入的dataframe
    :param bookings: 预订信息列表，每个元素是一个包含(room_name, start_time, end_time, name)的元组
    :return: 更新后的dataframe
    """
    # from datetime import datetime, timedelta

    def time_interval_str(t):
        return f'{t.strftime("%H:%M")} - {(t + timedelta(minutes=30)).strftime("%H:%M")}'

    for room_name, start_time, end_time, user_name in bookings:
        try:
            # 去除秒部分，转换为'HH:MM'
            start_dt = datetime.strptime(start_time, '%H:%M:%S').replace(second=0)
            end_dt = datetime.strptime(end_time, '%H:%M:%S').replace(second=0)

            start_interval = time_interval_str(start_dt)
            end_interval = time_interval_str((end_dt - timedelta(minutes=30)))  # 不包含end_time所在的时间段

            # 计算索引
            start_idx = df.columns.get_loc(start_interval)
            end_idx = df.columns.get_loc(end_interval)

            # 将选定的时间段标记为用户名字
            for col in df.columns[start_idx:end_idx+1]:  # 包含预订结束时间之前的时间段
                if not df.at[room_name, col]:  # 如果已经被预订，则不覆盖
                    df.at[room_name, col] = user_name
        except KeyError:
            continue
        except Exception as e:
            raise e

    return df.fillna('')  # 返回时也确保NaN被替换为空格


def filter_future_timeslots(df):
    """
    筛选出给定DataFrame中当前时间之后的时间段。
    :param df: 输入的dataframe
    :return: 只包含未来时间段的dataframe
    """
    current_time = datetime.now().time()

    # 获取当前时间之后的所有时间段
    future_cols = [col for col in df.columns if datetime.strptime(col.split(' - ')[1], '%H:%M').time() > current_time]

    # 返回只包含未来时间段的dataframe
    return df[future_cols]


def get_reserved(meeting_date=None, start_time="00:00:00", user_id="", user_name="", platform=""):
    url = f"https://{URL_PREFIX}.unidt.com/meeting-room/meeting-room/reservation/list"

    today = date.today().strftime("%Y-%m-%d")
    if meeting_date is None:
        meeting_date = today

    if meeting_date == "":
        full_start = f"{today} {start_time}"
        full_end = ""
    else:
        full_start = f"{meeting_date} {start_time}"
        full_end = f"{meeting_date} 23:59:59"

    if not platform:
        platform = "agent" if not (user_id and user_name) else "wecom"

    payload = json.dumps({
        "userPlatform": platform,
        "userId": "" if not user_id else user_id,
        "userName": "" if not user_name else user_name,
        "status": ["RESERVED"],
        "meetingRoomIds": [],
        "startTime": full_start,
        "endTime": full_end
    })
    print("meeting payload: ", payload)
    headers = {
        'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    return response.json()


def generate_meeting_room_context(data):
    """
    根据已过滤的会议室预定记录生成自然语言描述的上下文内容。

    :param data: list, 已过滤的会议室预定记录列表（如：仅包含当天数据）
    :return: str, 自然语言描述的上下文内容
    """
    if not data:
        return "无。"

    # 按开始时间排序
    data.sort(key=lambda x: x['startTime'])

    # 构建上下文
    context_lines = ["以下是当天的会议室预定情况："]

    for entry in data:
        start_time = entry['startTime']
        end_time = entry['endTime']
        user_name = entry['userName']
        department = entry['userDepartment']
        room_name = entry['meetingRoom']['name']
        status = entry['status']

        if status == "RESERVED":
            line = f"{start_time} 至 {end_time}，{user_name}（{department}）预定了“{room_name}”。"
            context_lines.append(line)

    return "\n".join(context_lines)

def join_with_html_break(original_value, mapping_dict):
    """
    如果能在字典中找到后缀，则返回 '原值<br>后缀'。
    否则，只返回原值。
    """
    suffix = mapping_dict.get(original_value)
    if suffix:
    # 将 \n 替换为 <br>
        return f"{original_value}<br>{suffix}"
    else:
        return original_value


def get_available_room(user_id="", user_name="", cur_user="", **kwargs):
    try:
        meeting_date = kwargs.get("date", "")
        today = date.today().strftime("%Y-%m-%d")
        if not meeting_date:
            meeting_date = today
        data = get_reserved(meeting_date=meeting_date, user_id=user_id, user_name=user_name, platform="wecom")["data"]
        df = create_meeting_room_df()
    except Exception as e:
        raise e

    try:
        meeting_context = generate_meeting_room_context(data)
        records = []
        for item in data:
            record_date = datetime.strptime(item["startTime"], '%Y-%m-%d %H:%M:%S').date().strftime('%Y-%m-%d')
            start_time = datetime.strptime(item["startTime"], '%Y-%m-%d %H:%M:%S').time().strftime('%H:%M:%S')
            end_time = datetime.strptime(item["endTime"], '%Y-%m-%d %H:%M:%S').time().strftime('%H:%M:%S')
            meeting_room = item["meetingRoom"]["name"]
            user_name = item["userName"]
            department = item.get("userDepartment", None)
            if user_name != cur_user and department:
                user_name = department
            if record_date == meeting_date and item["status"] == "RESERVED":
                print("record!!", (meeting_room, start_time, end_time, user_name))
                records.append((meeting_room, start_time, end_time, user_name))

        if not records:
            print("no records!!!")
        df = book_meeting_rooms(df=df, bookings=records)
        if meeting_date == today:
            df = filter_future_timeslots(df)
        # available_res = df.to_dict(orient="records")
        # for i, record in enumerate(available_res):
        #     record["会议室名称"] = df.index[i]

        df_transposed = df.T
        df_transposed_new = copy.deepcopy(df_transposed)
        # Add floor info
        try:
            original_columns = df_transposed.columns
            new_columns = [join_with_html_break(col, MEETING_ROOM_FLOOR_MAP) for col in original_columns]
            df_transposed_new.columns = new_columns
            df_transposed = df_transposed_new
        except Exception as e:
            print("error: ", e)
        html_table = df_transposed.to_html(escape=False, index=True)
        options = {
            'width': WIDTH,  # 设置输出图像的宽度
            'zoom': 1,  # 增加缩放比例
            'crop-w': CORP_W  # 设置裁剪后的宽度
        }
        img_path = f'{TMP_PATH}{str(uuid.uuid4())}.png'
        imgkit.from_string(reformat_html(html_table), img_path, options=options, css=f"{CSS_PATH}agent-table.css")
        img_path = round_corners(
            image_path=img_path,
            output_path=img_path,
            radius=22
        )

        url = tos_client.upload_file(
            filename=img_path,
            target_dir=f"agent/meeting/"
        )
        if url:
            try:
                os.remove(img_path)
                print(f"Local file {img_path} has been deleted.")
            except Exception as e:
                print(f"Error occurred while deleting the local file {img_path}: {e}")

        return url, meeting_context

    except Exception as e:
        raise e


def get_records(user_id="", user_name=""):
    try:
        now = datetime.now().strftime('%H:%M:%S')
        records = get_reserved(meeting_date="", start_time=now, user_id=user_id, user_name=user_name)
        data = records["data"]
        record_text = ""
        for item in data:
            record_date = datetime.strptime(item["startTime"], '%Y-%m-%d %H:%M:%S').date().strftime('%Y-%m-%d')
            start_time = datetime.strptime(item["startTime"], '%Y-%m-%d %H:%M:%S').time().strftime('%H:%M:%S')
            end_time = datetime.strptime(item["endTime"], '%Y-%m-%d %H:%M:%S').time().strftime('%H:%M:%S')
            meeting_room = item["meetingRoom"]["name"]
            meeting_id = item["id"]
            record_text += f"- 预定记录id: {meeting_id} - 会议室名字：{meeting_room} - 会议日期：{record_date} - 会议开始时间：{start_time} - 会议结束时间：{end_time}\n"
        return record_text
    except Exception as e:
        raise e


def modify(user_id="", user_name="", **kwargs):
    url = f"https://{URL_PREFIX}.unidt.com/meeting-room/meeting-room/reservation/update"

    room_name = kwargs.get("meeting_room", "")
    meeting_date = kwargs.get("date", "")
    start_time = f"{meeting_date} {kwargs.get('start_time', '00:00:00')}"
    end_time = f"{meeting_date} {kwargs.get('end_time', '00:00:00')}"
    meeting_id = parse_integer(kwargs.get("record_id", ""))

    payload = json.dumps({
      "meetingRoomId": MEETING_ROOM_ID_MAP.get(room_name, ""),
      "startTime": start_time,
      "endTime": end_time,
      "userPlatform": "agent" if not (user_id and user_name) else "wecom",
      "userId": "test" if not user_id else user_id,
      "userName": "test" if not user_name else user_name,
      "id": meeting_id
    })
    headers = {
      'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    return response.json()


def cancel(**kwargs):
    url = f"https://{URL_PREFIX}.unidt.com/meeting-room/meeting-room/reservation/cancel"

    meeting_id = parse_integer(kwargs.get("record_id", ""))

    payload = json.dumps({
      "id": meeting_id
    })
    headers = {
      'Content-Type': 'application/json'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    return response.json()

def get_following_dates_as_string(input_date_str):
    # 将输入日期字符串转为 datetime 对象
    input_date = datetime.strptime(input_date_str, "%Y-%m-%d").date()

    # 获取该日期是星期几（0=周一，6=周日）
    input_weekday = input_date.weekday()

    # 构建中文星期列表
    weekdays_zh = ["星期一/周一/礼拜一", "星期二/周二/礼拜二", "星期三/周三/礼拜三", "星期四/周四/礼拜四", "星期五/周五/礼拜五", "星期六/周六/礼拜六", "星期日/周日/礼拜天/星期天"]

    # 自动获取中文星期名称
    chinese_weekday = weekdays_zh[input_weekday]

    result = f"本周的日期：\n"

    # 计算本周剩余的日期
    current_week_dates = []
    for i in range(input_weekday + 1, 7):
        delta = i - input_weekday
        next_day = input_date + timedelta(days=delta)
        current_week_dates.append(next_day)

    # 添加本周剩余日期及星期
    for day in current_week_dates:
        zh_weekday = weekdays_zh[day.weekday()]
        result += f"{day} {zh_weekday}\n"

    result += "\n下周的日期：\n"
    # 计算下周的第一天
    next_week_start = input_date + timedelta(days=(7 - input_weekday))
    next_week_dates = [next_week_start + timedelta(days=i) for i in range(7)]
    for day in next_week_dates:
        zh_weekday = weekdays_zh[day.weekday()]
        result += f"{day} {zh_weekday}\n"

    return result.strip()  # 去掉末尾换行

