import requests
import json
from datetime import datetime
import pandas as pd

from utils.common_utils import is_true, parse_integer
from extra.fwd_knowledge import PRODUCT_ID_MAP, PLAN_ID_MAP

url = "https://apihk.fwd.com.hk/sales-api/v1/quotation/illustrate"
API_KEY = "Mto6MYNXkJgGegOHGXPV1fuWOtot8WlW"

def calculate_anb(birth_date_str):
    current_date = datetime.now()
    current_year = current_date.year
    current_month = current_date.month
    current_day = current_date.day

    try:
        birth_date = datetime.strptime(birth_date_str, "%Y-%m-%d")
    except ValueError:
        return None

    birth_year = birth_date.year
    birth_month = birth_date.month
    birth_day = birth_date.day

    anb = current_year - birth_year

    # 判断是否需要加1
    if (current_month, current_day) < (birth_month, birth_day):
        anb += 1

    return anb


def compare_dicts_by_keys(dict1, dict2, keys):
    print("keys to check: ", keys)
    for key in keys:
        # Check if the key exists and compare the corresponding values
        if dict1.get(key) != dict2.get(key):
            return True
    return False


def reformat_api_res(api_res, dob, need_withdrawal, from_term, to_term, amount):
    columns = api_res["quotation"]["illustration"]["rawColumns"]
    cash = api_res["quotation"]["illustration"]["rawColumns"]["base"]["cash"]

    pol_year = columns["polYear"]
    tpp_base = columns["tppBase"]
    gcv_base = columns["gcvBase"]
    tcv_base = cash["tcv"]

    df = pd.DataFrame.from_dict(
        {
            "End of Policy Year": pol_year,
            "Total Premiums Paid": tpp_base,
            "Guaranteed Cash Value": gcv_base,
            "Total Cash Value(with non-Guaranteed Cash Value)": tcv_base
        }
    )
    df["Total Cash Value(with non-Guaranteed Cash Value)"] = df["Total Cash Value(with non-Guaranteed Cash Value)"].astype(int)
    anb_base = calculate_anb(dob)
    policy_years = [1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 100]
    withdrawal_value = ["-"] * len(df)

    if need_withdrawal:
        policy_years.append(from_term)
        policy_years.append(to_term)
        policy_years = sorted(set(policy_years))

        num_elements = to_term - from_term + 2
        arithmetic_sequence = [amount + i * amount for i in range(num_elements)]

        for i, value in enumerate(arithmetic_sequence):
            withdrawal_value[from_term + i - 1] = value
    formatted_policy_years = [f"{str(x)}({str(anb_base + x)} yrs)" if x not in [3, 4, 5] else str(x) for x in policy_years]

    df.loc[:, "Withdrawal(total)"] = withdrawal_value
    df = df[
        [
            "End of Policy Year",
            "Total Premiums Paid",
            "Withdrawal(total)",
            "Guaranteed Cash Value",
            "Total Cash Value(with non-Guaranteed Cash Value)"
        ]
    ]

    filtered_df = df[df["End of Policy Year"].isin(policy_years)]
    filtered_df.loc[:, "End of Policy Year"] = filtered_df["End of Policy Year"].astype(object)
    filtered_df.loc[:, "End of Policy Year"] = formatted_policy_years
    result_dict = filtered_df.to_dict(orient="records")

    return result_dict


def get_illustration_result(**kwargs):
    headers = {
        "Content-Type": "application/json",
        "apikey": API_KEY,
    }

    plan_name = kwargs.get("planName", "")
    plan_code = PLAN_ID_MAP.get(plan_name, "")
    dob = kwargs.get("dateOfBirth", "")

    need_withdrawal = is_true(kwargs.get("needWithdrawal", "no"))
    withdrawal = {
        "withdrawalInput": [
            {
                "inflationRate": 3,
                "fromTerm": parse_integer(kwargs.get("fromTerm", "")),
                "toTerm": parse_integer(kwargs.get("toTerm", "")),
                "amount": parse_integer(kwargs.get("withdrawalAmount", ""))
            }
        ]
    } if need_withdrawal else None

    request_body = {
        "pid": plan_code,
        "quotation": {
            "proposers": [
                {
                    "dob": f"{dob}T12:00:00Z" if dob else "",
                    "gender": kwargs.get("gender", ""),
                    "residentCountry": "HK",
                    "occupation": "AV-AV01",
                    "smoker": is_true(kwargs.get("smoker", "no")),
                }
            ],
            "agent": {
                "agentId": "22832000",
                "location": "HK"
            },
            "insured": {
                "relationship": "SELF",
                "gender": kwargs.get("gender", ""),
                "smoker": "Y" if is_true(kwargs.get("smoker", "no")) else "N",
                "hasLocalIdCard": True,
                "residentCountry": "HK",
                "dob": f"{dob}T12:00:00Z" if dob else "",
                "occupation": "AV-AV01",
                "fullName": ""
            },
            "basicInfo": {
                "proposeDT": "2024-04-15T09:05:30.756Z",
                "paymentMode": "A",
                "backDate": None,
                "currency": kwargs.get("currency", ""),
            },
            "quoteType": "quote",
            "channel": "TA",
            "pid": "MFA2",
            "plans": [
                {
                    "pid": plan_code,
                    "premiumTerm": parse_integer(kwargs.get("premiumTerm", "")),
                    "calcBy": "notionalAmount",
                    "notionalAmount": parse_integer(kwargs.get("notionalAmount", "")),
                }
            ],
            "alterations": withdrawal,
            # "alterations": None,
            "policyOptions": {
                "pdaOption": "N"
            },
            "summary": {
                "autoAttached": True
            }
        },
        "currentUser": {
            "channel": "TA"
        }
    }

    try:
        json_body = json.dumps(request_body)
        print(json.dumps(request_body, indent=4, ensure_ascii=False))
        response = requests.post(url, headers=headers, data=json_body)
        if response.status_code == 200:
            api_res = response.json()
        else:
            api_res = response.text
        return api_res
    except Exception as e:
        print("api error", e)
        raise e


def illustration_with_cache(api_res, **kwargs):
    need_withdrawal = is_true(kwargs.get("needWithdrawal", "no"))
    dob = kwargs.get("dateOfBirth", "")

    res = reformat_api_res(
        api_res,
        dob=dob,
        need_withdrawal=need_withdrawal,
        from_term=parse_integer(kwargs.get("fromTerm", "")),
        to_term=parse_integer(kwargs.get("toTerm", "")),
        amount=parse_integer(kwargs.get("withdrawalAmount", ""))
    )

    return res
