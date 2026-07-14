PLAN_ID_MAP = {
    "尊衛您（寰譽版）醫療計劃": "HVS8",
    "盈聚‧天下壽險計劃": "MFA2"
}

PRODUCT_ID_MAP = {
    "尊衛您（寰譽版）醫療計劃": "VPRIMES",
    "危疾應援保(升級版)": "CXDSPR",
}

COMMON_SLOT_INFO = """
请严格按照如下指令处理：
1. 如果用户提供了年龄(如"50歲"，"46岁"等等)，请按照今天的日期推算出生日期，并按照YYYY-MM-DD的格式保留dateOfBirth实体。
2. 注意忽略对话内容dialogue中的生日格式(可能是YYYY-MM)，请严格按照slot_info中的生日格式YYYY-MM-DD保留dateOfBirth实体。
"""

VPRIME_SLOT_INFO = """
如果planName为"尊衛您（寰譽版）醫療計劃"，请严格按照如下指令处理：
1. 如果识别到了classlevel2实体，请不要和保实体信息（如保额货币类型、保额数额等）进行过度关联，保留完整的classlevel2实体即可。
2. 请注意classlevel1(保障级别)的别名，如果用户提供保障级别是"标准"、"标准版"等，请将其转换为"STA"；
3. 请注意classlevel1(保障级别)的别名，如果用户提供保障级别是"特等"、"特等版"等，请将其转换为"SUP"。
4. 请注意classlevel2的别名，如果识别到了classlevel2是“港元25000”，“港元2萬5”，“2萬5”等类似表述，请将其自动转为“25000”等。
5. 请将premiumTerm的值设置为"不需要"。
6. 请将sumInsured的值设置为"不需要"。
7. 如果用户提供了自己的居住信息，请按照以下逻辑与isMainland(是否中国内地居住)实体进行关联：內地(mainland, MCV)、非內地(HK, other, 香港, 其他)。
"""

CRISIS_SLOT_INFO = """
如果planName为"危疾應援保(升級版)"，请严格按照如下指令处理：
1. 请将classlevel1和classlevel2实体值均设置为"不需要"。
2. 请注意premiumTerm的别名，如果识别到了premiumTerm是"10pay"，"10年", "十年"等类似表述，请将其自动转为"10"等。
3. 请注意投保额数目的别名，如果是“十万港币”，“十万块”，“十万”，请将其自动转为"100000"等。
4. 请将isMainland的值设置为"no"。
5. 请将hasLocalIdCard的值设置为"yes"。
6. 请严格按照YYYY-MM-DD的格式保留dateOfBirth实体。
"""

MFA2_SLOT_INFO = """
如果planName为"盈聚‧天下壽險計劃"，请严格按照以下指令处理：
1. 如果当前needWithdrawal(是否需要提款)的值为"no"，则将withdrawalAmount, fromTerm, toTerm槽位的值设置为"不需要"。
2. 如果当前needWithdrawal(是否需要提款)的值为"yes"，则将withdrawalAmount, fromTerm, toTerm槽位的值设置为None或是用户提供的实体值。
3. 请注意名义金额数目的别名，如果是“十万美金”，“十万块”，“十万”，请将其自动转为"100000"等。
"""

FWD_SLOT_INFO = {
    "尊衛您（寰譽版）醫療計劃": VPRIME_SLOT_INFO,
    "危疾應援保(升級版)": CRISIS_SLOT_INFO,
    "盈聚‧天下壽險計劃": MFA2_SLOT_INFO
}

COMMON_RESPONSE_INFO = """
在引导用户填槽时，请按照以下规则生成话术：
1. 涉及到多个槽位时，按照Markdown格式分点进行询问：按照"- 槽位中文名：可选值，默认值"进行询问, 以"-"符号开头。
2. 如果涉及到isMainland(是否中国内地居住)槽位，请按照"是否中国内地居住：內地（mainland, MCV）/非內地（HK, other, 香港, 其他）"进行询问。
3. 在询问用户出生日期(dateOfBirth)时，请按照"年龄：实际年龄"进行询问。
"""

VPRIME_RESPONSE_INFO = """
如果planName为"尊衛您（寰譽版）醫療計劃"，
语言：请使用繁体中文输出
请引导用户按照以下规则进行填槽：
1. 请引导用户填入classlevel1的值，且必须是以下几个选项中的一个："STA"(标准、标准版)，"SUP"(特等、特等版)。如果当前槽位信息中的classlevel1值不在这些选项之内，请引导用户重新填入该值。
2. 请引导用户填入classlevel2的值，且必须是以下几个选项中的一个："0", "16000", "25000", "50000", "100000", "250000"。如果当前槽位信息中的classlevel2值不在这些选项之内，请引导用户重新填入该值。
3. 不要询问用户保费期限(premiumTerm)的内容。
4. 不要询问用户投保额数目(sumInsured)的内容。
"""

CRISIS_RESPONSE_INFO = """
如果planName为"危疾應援保(升級版)"，
语言：请使用繁体中文输出. 
请引导用户按照以下规则进行填槽：
1. 必须引导用户填入premiumTerm的内容。
2. 必须引导用户填入投保额数目(sumInsured)的内容。
3. 如果planName为"危疾應援保(升級版)"，不要询问用户保障级别(classlevel1)和自付费等级(classlevel2)的内容。
4. 不要询问用户关于是否中国内地居住(isMainland)的内容。
5. 不要询问用户关于是否使用HKID(hasLocalIdCard)的内容。
"""

MFA2_RESPONSE_INFO = """
如果planName为"盈聚‧天下壽險計劃"，
语言：请使用繁体中文输出. 
请引导用户按照以下规则进行填槽：
1. 如果当前needWithdrawal(是否需要提款)的值为"no"，不要询问用户关于withdrawalAmount, fromTerm, toTerm的内容。
2. 如果当前needWithdrawal(是否需要提款)的值为"yes"，必须引导用户填入withdrawalAmount, fromTerm, toTerm的内容。
3. 请引导用户填入premiumTerm的值，且必须是以下几个选项中的一个，并注意选项的别名，如果用户提供别名，不要再询问用户确认："1"(1pay), "2"(2pay), "3"(3pay), "5"(5pay), "10"(10pay), "18"(18pay)。
4. 请引导用户填入currency(保额货币)的值，必须是以下几个选项中的一个："HKD"(港币), "USD"(美元), "RMB"(人民币), "GBP"(英镑), "AUD"(澳元), "SGD"(新加坡元), "EUR"(欧元)。
5. 注意currency的别名，如果用户已经提供别名(如"100000美元"，"两万港币"等)，不要再询问用户确认："HKD"(港币), "USD"(美元), "RMB"(人民币), "GBP"(英镑), "AUD"(澳元), "SGD"(新加坡元), "EUR"(欧元)。
6. 在引导用户填入fromTerm的值时，请引导用户填入开始领取的保单周年。
7. 在引导用户填入toTerm的值时，请引导用户填入结束领取的保单周年。
8. 在引导用户填入fromTerm, toTerm, withdrawalAmount的值时，请提醒用户总提取金额的值不能大于notionalAmount的值。
"""

FWD_DEFAULT_RESPONSE_INFO = """
语言：请使用繁体中文输出. 
注意不要询问用户保障级别(classlevel1), 自付费等级(classlevel2), 保费期限(premiumTerm), 投保额数目(sumInsured)的内容。
在询问用户出生日期(dateOfBirth)时，不要使用如"xxxx-xx-xx"的询问格式，使用"YYYY-MM-DD"这样的标准格式
"""

FWD_RESPONSE_INFO = {
    "尊衛您（寰譽版）醫療計劃": VPRIME_RESPONSE_INFO,
    "危疾應援保(升級版)": CRISIS_RESPONSE_INFO,
    "盈聚‧天下壽險計劃": MFA2_RESPONSE_INFO
}

PREMIUM_API_PROMPT  = """
保费信息：如果响应内容表示调用成功，请使用繁体中文输出，请告知用户全面的保费信息，但不要输出为响应内容中的None或者null值；如果响应内容表示调用失败，请使用繁体中文输出，根据响应内容告知用户保费计算失败原因。注意不要在告知内容中包含'API调用'等类似表述。
"""

ILLUSTRATION_API_PROMPT = """
保费及保单价值信息：请使用繁体中文输出，如果响应内容为保费及保单价值信息数据，请以Markdown表格形式（每条数据为一行，按照原数据的列名，不要翻译成中文，数字请按照千位分隔符进行数字格式化）告知用户全面的保费及保单价值信息，但不要输出为响应内容中的None或者null值；如果响应内容表示调用失败，请使用繁体中文输出，根据响应内容告知用户保费计算失败原因。注意不要在告知内容中包含'API调用'等类似表述。
"""

POLY_YEAR_PROMPT = """
并以如下话术告知用户：
下次生日年龄: %anb%
回本: 預期大概在%year_cover%年
翻倍: 預期大概在%year_double%年
"""

FWD_API_PROMPT = {
    "尊衛您（寰譽版）醫療計劃": PREMIUM_API_PROMPT,
    "危疾應援保(升級版)": PREMIUM_API_PROMPT,
    "盈聚‧天下壽險計劃": ILLUSTRATION_API_PROMPT,
}
