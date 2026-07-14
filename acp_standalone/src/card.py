import requests
import os

import numpy as np
from datetime import datetime

import cv2
from shutil import copyfile
from PIL import Image, ImageDraw, ImageFont

from .tos_utils import TosClient

from configs import WECOM_REQUEST_URL, TOS_BACK_IMG_URL
from configs import TMP_PATH
from configs import FONT_PATH, IMG_PATH


POSITIONS = {
    "name_zh": (65, 260),
    "name_en": (65, 322),
    "job_title_zh": (65, 400),
    "job_title_en": (65, 440),
    "tel": (120, 551),
    "email": (120, 609)
}

FONT_BOLD_PATH = f"{FONT_PATH}/SourceHanSansCN-Bold.otf"
FONT_SEMIBOLD_PATH = f"{FONT_PATH}/SourceSansPro-Semibold.otf"

FONTS = {
    "font_48_name": ImageFont.truetype(FONT_BOLD_PATH, 48),
    "font_32_english_name": ImageFont.truetype(FONT_SEMIBOLD_PATH, 32),
    "font_28_title": ImageFont.truetype(FONT_BOLD_PATH, 28),
    "font_28_english_title": ImageFont.truetype(FONT_SEMIBOLD_PATH, 28)
}

FONT_MAP = {
    "name_zh": FONTS["font_48_name"],
    "name_en": FONTS["font_32_english_name"],
    "job_title_zh": FONTS["font_28_title"],
    "job_title_en": FONTS["font_28_english_title"],
    "tel": FONTS["font_28_english_title"],
    "email": FONTS["font_28_english_title"]
}

NAME_EN_LIST = {
    'yueji.zhang@unidt.com': 'Tommy Zhang',
    'jiexian.gong@unidt.com': 'Winnie Gong',
    'yanxia.wang@unidt.com': 'Ashley Wang',
    'guijiang.wang@unidt.com': 'Zara Wang',
}

POSITION_EN_LIST = {
    'CEO': 'Chief Executive Officer',
    'CFO': 'Chief Financial Officer',
    'Java工程师': 'Java Engineer',
    'U3D工程师': 'Unity3D Engineer',
    'UI设计师': 'UI Designer',
    'VP': 'Vice President',
    '专家': 'Expert',
    '事业部总经理': 'Head of Business',
    '产品经理': 'Product Manager',
    '前端工程师': 'Front-end Engineer',
    '副总经理': 'Vice President',
    '历史文化研究员': 'Cultural and Historical Researcher',
    '商务总监': 'Head of Business',
    '实习生': 'Intern',
    '展陈文案策划专员': 'Exhibition Copywriting and Planning Specialist',
    '展陈空间策划师': 'Exhibition Space Planner',
    '平台销售总监': 'Head of Platform Sales',
    '数据工程师': 'Data Engineer',
    '法务高级总监': 'Senior Director, Legal',
    '生物信息工程师': 'Bioinformatics Engineer',
    '生物信息研究员': 'Bioinformatics Researcher',
    '算法实习生': 'Algorithm Intern',
    '算法研究员兼部门总监': 'Head of Algorithm, Researcher',
    '董事长': 'Chairman of the Board',
    '见习设计师': 'Junior Designer',
    '视觉设计师': 'Visual Designer',
    '解决方案经理': 'Project Manager',
    '设计顾问': 'Design Consultant',
    '运营总监': 'Head of Operations',
    '销售总监': 'Head of Sales',
    '项目经理': 'Project Manager',
    '高级VP': 'Senior VP',
    '产品总监': 'Head of Product',
    '解决方案总监': 'Head of Solution Design',
    '高级运营专员': 'Senior Operations Specialist',
    '高级项目经理兼解决方案经理': 'Senior Project Manager and Solutions Manager',
    '政府事务总监': 'Head of Government Affairs and Relations',
    '项目专员': 'Project Specialist',
    '大区销售经理': 'Regional Sales Manager',
    '工业应用开发工程师': 'Software Development Engineer of Industrial Applications',
    '软件工程师': 'Software Engineer',
    '财务分析经理': 'Financial Analysis Manager',
    '算法工程师(工业应用)': 'Algorithm Engineer (Industrial Applications)',
    '人力行政专员': 'HR and Administrative Specialist',
    '人事经理': 'HR Manager',
    '产品主管': 'Product Supervisor',
    '认知智能算法研究员': 'Cognitive Intelligence Algorithm Researcher',
    '总经理助理': 'General Manager Assistant',
    '市场专员': 'Marketing Specialist',
    '算法研究员': 'Algorithm Researcher',
    '产品解决方案': 'Product Solutions',
    '市场总监': 'Head of Marketing',
    '技术经理': 'Technical Manager',
    '技术专家': 'Technical Expert',
    '技术支持工程师': 'Technical Support Engineer',
    '部门主任': 'Department Director',
    '市场拓展部总经理': 'Market Development General Manager',
    '算法工程师': 'Algorithm Engineer',
    '项目总监': 'Project Director',
    '技术总监': 'Technical Director',
    '售前工程师': 'Pre-sales Engineer',
    '销售经理': 'Sales Manager',
    '产品运营专员': 'Product Operations Specialist',
    '人事专员': 'HR Specialist',
    '出纳专员': 'Cashier Specialist',
    '算法和模型工程师': 'Algorithm and Model Engineer',
    '公司副总经理兼首席运营官(COO)': 'Deputy General Manager and Chief Operating Officer',
    '项目总监(兼售前)': 'Project and Pre-sales Director ',
    '华东区销售总监': 'East China Sales Director',
    '总账会计': 'General Ledger Accountant',
    '产品助理': 'Product Assistant',
    '架构师': 'Architect',
    '行政商务总监': 'Administrative and Business Director',
    '大模型算法工程师': 'LLM Algorithm Engineer',
    '行政专员': 'Administrative Specialist',
    '财务总监': 'Head of Finance',
    '测试工程师': 'Software Test Engineer',
    '财务专员': 'Finance Specialist',
    'IT工程师': 'IT Engineer',
    '高级顾问': 'Senior Consultant',
    '销售&解决方案总监': 'Head of Sales & Solutions',
    '法务专员': 'Legal Specialist',
    '售前解决方案工程师': 'Pre-sales Solutions Engineer',
    '人力行政总监': 'Head of HR and Administration'
}

tos_client = TosClient()


def get_en_name(email):
    try:
        if email in NAME_EN_LIST:
            return NAME_EN_LIST[email]        
        return ' '.join([x.capitalize() for x in email.split('@')[0].split('.')])
    except IndexError:
        print("[NameCard|get_en_name] Error: Invalid email format.")
    except Exception as e:
        print(f"[NameCard|get_en_name] An unexpected error occurred: {e}")


def get_user_info(user_id):
    headers = {
        "Accept": "*/*",
        "Content-Type": "application/json"
    }

    data = {
        "platforms": [],
        "userIds": [user_id],
        "username": "",
        "email": "",
        "position": ""
    }

    try:
        response = requests.post(WECOM_REQUEST_URL, headers=headers, json=data)

        response.raise_for_status()
        response_data = response.json()['data'][0]

        user_name = response_data['username']
        email = response_data['email']
        position = response_data['position']
        user_name_en = get_en_name(email)
        position_en = POSITION_EN_LIST.get(position, ' ')
        tel = response_data.get('mobile', '')

        return {
            "name_zh": user_name,
            "name_en": user_name_en,
            "job_title_zh": position,
            "job_title_en": position_en,
            "email": email,
            "tel": tel,
        }

    except requests.exceptions.RequestException as e:
        print(f"[NameCard] Error occurred when fetching user info: {e}")
        if hasattr(e.response, 'text'):
            print(f"[NameCard] Response text: {e.response.text}")


def get_namecard(slot_info, front_image_path=f"{IMG_PATH}/card_front.png", back_image_path=f"{IMG_PATH}/card_back.png"):
    pil_img = Image.open(front_image_path)

    try:
        for k, v in slot_info.items():
            if v:
                print(f"[NameCard|draw_namecard] Processing slot: {k} with value: {v}")
                print(f"[NameCard|draw_namecard] Using position: {POSITIONS.get(k)} and font: {FONT_MAP.get(k)}")
                draw = ImageDraw.Draw(pil_img)
                draw.text(POSITIONS[f"{k}"], v, font=FONT_MAP[f"{k}"], fill=(89, 87, 88))
    except Exception as e:
        print(f"[NameCard|draw_namecard] Error occurred while drawing text: {e}")

    img = np.array(pil_img)
    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Process Front
    output_front_image_path = os.path.join(f'{TMP_PATH}',f'unidt_business_card_{slot_info["name_zh"]}_{timestamp}_front.png')
    success, encoded_image = cv2.imencode('.png', img)

    if success:
        encoded_image.tofile(output_front_image_path)
        print(f"Image successfully saved to: {output_front_image_path}")
    else:
        print("Error: Could not encode image for saving.")

    url_front = tos_client.upload_file(filename=output_front_image_path, target_dir=f"agent/namecard/")
    if url_front:
        try:
            os.remove(output_front_image_path)
            print(f"Local file {output_front_image_path} has been deleted.")
        except Exception as e:
            print(f"Error occurred while deleting the local file {output_front_image_path}: {e}")

    # Process Back:
    # TODO: 直接上传tos
    # output_back_image_path = os.path.join(f'{TMP_PATH}',f'unidt_business_card_{slot_info["name_zh"]}_{timestamp}_back.png')
    # copyfile(back_image_path, output_back_image_path)

    # url_back = tos_client.upload_file(filename=output_back_image_path, target_dir=f"agent/namecard/")
    # if url_back:
    #     try:
    #         os.remove(output_back_image_path)
    #         print(f"Local file {output_back_image_path} has been deleted.")
    #     except Exception as e:
    #         print(f"Error occurred while deleting the local file {output_back_image_path}: {e}")

    return url_front, TOS_BACK_IMG_URL