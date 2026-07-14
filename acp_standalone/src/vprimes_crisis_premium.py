import requests
import json
import time

from utils.common_utils import is_true, parse_integer
from extra.fwd_knowledge import PRODUCT_ID_MAP, PLAN_ID_MAP


KONG_GATEWAY_DOMAIN = "https://apihk.fwd.com.hk"
API_KEY = "Mto6MYNXkJgGegOHGXPV1fuWOtot8WlW"


def get_premium_value(**kwargs):
    headers = {
        "content-type": "application/json",
        "apikey": API_KEY
    }

    # 设置API端点和环境变量
    env = "PRD"
    location = "HK"
    lang = "zh"
    timestamp = str(int(time.time()))

    plan_name = kwargs.get("planName", "")
    if kwargs.get("planCode", ""):
        plan_code = kwargs.get("planCode", "")
    else:
        plan_code = PLAN_ID_MAP.get(plan_name, "")

    if kwargs.get("planName", "") == "危疾應援保(升級版)":
        option_code = f"{kwargs.get('premiumTerm', '')} pay"
    else:
        option_code = None

    resident_country = "HK" if is_true(kwargs.get("isMainland", "no")) else "CN-BJ-BEIJING"

    premium_term = kwargs.get("premiumTerm", "")
    sum_insured = kwargs.get("sumInsured", "")

    if kwargs.get("planName", "") == "尊衛您（寰譽版）醫療計劃":
        classes = {
            "classlevel1": kwargs.get("classlevel1", "STA"),
            "classlevel2": kwargs.get("classlevel2", "0")
        }
        if premium_term == "不需要":
            premium_term = ""
        if sum_insured == "不需要":
            sum_insured = ""
    else:
        classes = None

    data = {
        "env": env,
        "lang": lang,
        "location": location,
        "timestamp": timestamp,
        "requestData": {
            "agentCode": "27941",
            "channel": "TA",
            "insured": {
                "residentCountry": resident_country,
                "hasLocalIdCard": is_true(kwargs.get("hasLocalIdCard", "no")),
                "dateOfBirth": kwargs.get("dateOfBirth", ""),
                "gender": kwargs.get("gender", ""),
                "occupation": "AV-AV01",
                "smoker": is_true(kwargs.get("smoker", "no"))
            },
            "plan": {
                "productId": PRODUCT_ID_MAP.get(kwargs.get("planName", "xxx"), ""),
                # "productId": "VPRIMES",
                "optionCode": option_code,
                "planCode": PLAN_ID_MAP.get(plan_name, ""),
                "classes": classes,
                "campaignCode": "",
                "renewalTerm": "",
                "policyTerm": "",
                "premiumTerm": premium_term,
                "currency": kwargs.get("currency", "HKD"),
                "premium": kwargs.get("premium", None),
                "sumInsured": sum_insured,
                "notionalAmount": kwargs.get("notionalAmount", None),
                "calcBy": kwargs.get("calcBy", None),
                "paymentTypeCode": "REGULAR",
                "paymentFrequency": kwargs.get("paymentFrequency", "ANNUAL"),
                "supportAfterConfine": is_true(kwargs.get("supportAfterConfine", None))
            }
        }
    }
    print("premium payload: ", data)
    try:
    # 发送POST请求
        response = requests.post(
            f"{KONG_GATEWAY_DOMAIN}/sales-api/v2/quotation/premium",
            headers=headers,
            data=json.dumps(data)
        )
        print(response.text)
    except Exception as e:
        print("api error", e)
        raise e

    return response.json()

def filter_premium_res(api_res, **kwargs):
    try:
        if kwargs["paymentFrequency"] == "ANNUAL":
            premium = f"{api_res['responseData']['grossAnnualPremium']} {kwargs['currency']}"
            return {"messageEn": api_res["messageEn"], "grossAnnualPremium": premium}
        if kwargs["paymentFrequency"] == "MONTHLY":
            premium = f"{api_res['responseData']['grossMonthlyPremium']} {kwargs['currency']}"
            return {"messageEn": api_res["messageEn"], "grossMonthlyPremium": premium}
    except Exception as e:
        print("premium exception: ", e)
        return api_res
