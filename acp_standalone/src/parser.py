import json
import copy
import re
from datetime import datetime
import time
from concurrent.futures import ThreadPoolExecutor
import traceback

from configs import LLM_ENGINE, GPT_ENGINE
from src.llm_core import LlmEngine, GptEngine
from utils import get_date, generate_gift_type

from .meeting_room import reserve, modify, get_available_room, get_records, cancel, round_to_previous_half_hour, round_to_half_hour_later, get_following_dates_as_string

from .gift import get_zero_quantity_gifts, get_gift_id, get_gift_stocks, apply_for_gift, get_gift_records, get_filtered_gift, get_uncleared_gifts, get_recommended_gift
from .dining import get_dining_record, reserve_dining, get_date_based_on_time
from .repair import ITEM_CATEGORY_MAP, ITEM_CATEGORY_MAP_RECONSTRUCTED, get_uncleared_items, repair
from .card import get_user_info, get_namecard

from extra.unidt_knowledge import SLOT_INDEX_INFO
from extra.unidt_knowledge import COMMON_SLOT_INFO as MEETING_COMMON_SLOT_INFO
from extra.unidt_knowledge import COMMON_RESPONSE_INFO as MEETING_COMMON_RESPONSE_INFO
from extra.unidt_knowledge import MEETING_INTENT_INFO, MEETING_GATHER_INFO, MEETING_RECORD_INFO, MEETING_SUCCESS_INFO, MEETING_FAIL_INFO, MEETING_RECORD_MISSING_INFO, MEETING_CANCEL_FAIL_INFO, MEETING_SLOT_EXTRA

from extra.unidt_knowledge import COMMON_GIFT_SLOT_INFO, GIFT_SUCCESS_PROMPT, GIFT_FAIL_PROMPT, GIFT_OUT_OF_STOCK_PROMPT, STOCK_RESPONSE_INFO, STOCK_QUERY_INFO, GIFT_RULES, GIFT_PICK_RULES
from extra.unidt_knowledge import DINING_GATHER_INFO, DINING_SLOT_INFO, DINING_SUCCESS_INFO, DINING_FAIL_INFO, DINING_QUERY_INFO, DINING_CONFIRM_INFO
from extra.unidt_knowledge import ITEM_PICK_RULES, REPAIR_CONFIRM_INFO, REPAIR_SUCCESS_INFO, REPAIR_FAIL_INFO
from extra.unidt_knowledge import NAMECARD_CONFIRM_INFO, NAMECARD_SUCCESS_INFO, NAMECARD_FAIL_INFO


class QueryParser:
    def __init__(self, user_id="", user_name=""):
        self.llm_engine = LlmEngine(name=LLM_ENGINE)
        self.executor = ThreadPoolExecutor(max_workers=2)

        # Cache for FWD scenes
        self.slot_cache = {}
        self.illustration_cache = None

        # Cache for quotation flow
        self.flow_slot_cache = {}

        # Unidt user config
        self.user_id = user_id
        self.user_name = user_name

        # Cache for unidt meeting room
        # self.llm_for_slot = LlmEngine(name="doubao-1.5-pro-32k")
        self.llm_for_slot = LlmEngine(name="volc-kimi-k2")
        self.meeting_id = None
        self.is_init = True
        self.is_succeed = False
        self.meeting_slot_cache = {}

        # Cache for unidt gift
        # self.llm_for_ner = LlmEngine(name="gpt-4o")
        self.llm_for_ner = LlmEngine(name="volc-kimi-k2")
        self.is_valid = False
        self.gift_id_map = {}
        self.gift_category_map = {}
        self.gift_table = None
        self.first_apply = True
        self.is_ok = False
        self.gift_slot_cache = {}

        # Cache for unidt dining room
        self.first_reserve = True
        self.is_good = False
        self.dining_slot_cache = {}

        # Cache for unit repair
        self.first_submit = True
        self.is_cleared = False
        self.repair_slot_cache = {}

        # Cache for unit namecard generation
        self.first_namecard = True
        self.is_successful_namecard = False
        self.namecard_slot_cache = {}

    def to_dict(self):
        return {
            "llm_engine": self.llm_engine.to_dict(),
            "llm_for_slot": self.llm_for_slot.to_dict(),
            "llm_for_ner": self.llm_for_ner.to_dict(),
            "slot_cache": self.slot_cache,
            "illustration_cache": self.illustration_cache,
            "flow_slot_cache": self.flow_slot_cache,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "meeting_id": self.meeting_id,
            "is_init": self.is_init,
            "is_succeed": self.is_succeed,
            "meeting_slot_cache": self.meeting_slot_cache,
            "is_valid": self.is_valid,
            "gift_id_map": self.gift_id_map,
            "gift_category_map": self.gift_category_map,
            "gift_table": self.gift_table,
            "first_apply": self.first_apply,
            "is_ok": self.is_ok,
            "gift_slot_cache": self.gift_slot_cache,
            "first_reserve": self.first_reserve,
            "is_good": self.is_good,
            "dining_slot_cache": self.dining_slot_cache,
            "first_submit": self.first_submit,
            "is_cleared": self.is_cleared,
            "repair_slot_cache": self.repair_slot_cache,
            "first_namecard": self.first_namecard,
            "is_successful_namecard": self.is_successful_namecard,
            "namecard_slot_cache": self.namecard_slot_cache
        }

    @staticmethod
    def from_dict(data):
        query_parser = QueryParser(user_id=data["user_id"], user_name=data["user_name"])
        query_parser.llm_engine = LlmEngine.from_dict(data["llm_engine"])
        query_parser.llm_for_slot = LlmEngine.from_dict(data["llm_for_slot"])
        query_parser.slot_cache = data.get("slot_cache", {})
        query_parser.illustration_cache = data.get("illustration_cache")
        query_parser.flow_slot_cache = data.get("flow_slot_cache", {})
        query_parser.meeting_id = data.get("meeting_id")
        query_parser.is_init = data.get("is_init", True)
        query_parser.is_succeed = data.get("is_succeed", False)
        query_parser.meeting_slot_cache = data.get("meeting_slot_cache", {})
        query_parser.is_valid = data.get("is_valid", False)
        query_parser.gift_id_map = data.get("gift_id_map", {})
        query_parser.gift_category_map = data.get("gift_category_map", {})
        query_parser.gift_table = data.get("gift_table", None)
        query_parser.llm_for_ner = LlmEngine.from_dict(data["llm_for_ner"])
        query_parser.first_apply = data.get("first_apply", True)
        query_parser.is_ok = data.get("is_ok", False)
        query_parser.gift_slot_cache = data.get("gift_slot_cache", {})
        query_parser.first_reserve = data.get("first_reserve", True)
        query_parser.is_good =data.get("is_good", False)
        query_parser.dining_slot_cache = data.get("dining_slot_cache", {})
        query_parser.first_submit = data.get("first_submit", True)
        query_parser.is_cleared =data.get("is_cleared", False)
        query_parser.repair_slot_cache = data.get("repair_slot_cache", {})
        query_parser.first_namecard = data.get("first_namecard", True)
        query_parser.is_successful_namecard = data.get("is_successful_namecard", False)
        query_parser.namecard_slot_cache = data.get("namecard_slot_cache", {})
        return query_parser

    def parse_intent(self, query, scene_title, history, intent_config, slot_config=None):
        """
        Recognize query intent.
        :param query:
        :param scene_title:
        :param history:
        :param intent_config:
        :param slot_config:
        :return: response text.
        """
        # if slot_config:
        #     required = [key for key in slot_config if not slot_config[key]["optional"]]
        #     required_slots = [slot_config[key] for key in required]
        #     intent_config["inform"]["desc"] += f"{'，'.join([x['name'] for x in required_slots])}。"

        intent_info = {key: intent_config[key]['desc'] for key in intent_config}

        if scene_title in ["华院计算会议室预定"]:
            extra_info = MEETING_INTENT_INFO
        else:
            extra_info = "无"

        prompt = f"""你是一个意图识别助手，需要返回最贴切的意图名称，当无法判断正确意图时，可返回闲聊意图。
        当前对话主题为：{scene_title}。所有候选意图名称与描述为：{intent_info}
        请结合当前的对话内容对以下话术进行意图分类，注意要求仅返回意图名称即可，千万不要返回其他内容。例如"{list(intent_info.keys())[0]}"。
        额外信息：
        {extra_info}
        当前对话内容dialogue:{history[-2:]}
        当前话术：{query}。意图为：
        """

        if slot_config:
            required_slots_name = "，".join([slot_config[k]["name"] for k in slot_config])
            prompt = prompt.replace("%slot_config%", required_slots_name)

        res = "".join([token for token in self.llm_engine.get_llm_res(query=prompt, temperature=0, do_sample=False)])
        # 意图识别进行后处理，当没有匹配到任何意图时，用闲聊chitchat作为兜底
        processed_res = "chitchat"
        sorted_intent_list = sorted(list(intent_info.keys()), key= lambda x:len(x), reverse=True)
        for each_intent in sorted_intent_list:
            if each_intent in res:
                processed_res = each_intent
                break

        print("***意图识别***")
        print(f"prompt: {prompt}")
        print(f"llm response: {res}")
        print(f"processed response: {processed_res}")

        return processed_res

    def parse_entity(self, history, query, scene_title, slot_config, slot_info):
        """
        Extract entities from query.
        :param history:
        :param query:
        :param slot_config:
        :return: response text.
        """
        print("***实体识别***")
        processed_slot_config = {}
        optional_slot_config = {}
        for k,v in slot_config.items():
            if not v["optional"]:
                each_slot_info = {"数据类型": v["dtype"], "实体描述": v["name"], "实体值样例": v["example"]}
                if v["options"]:
                    each_slot_info["实体候选值"] = v["options"]
                processed_slot_config[k] = each_slot_info
            else:
                each_slot_info = {"数据类型": v["dtype"], "实体描述": v["name"], "实体值样例": v["example"]}
                if v["options"]:
                    each_slot_info["实体候选值"] = v["options"]
                optional_slot_config[k] = each_slot_info

        date, weekday = get_date()

        if scene_title in ["华院计算会议室预定"]:
            try:
                record_res = get_records(self.user_id, self.user_name)
                if not record_res:
                    record_res = "无"
            except Exception as e:
                record_res = e
            try:
                date_info = get_following_dates_as_string(datetime.today().strftime("%Y-%m-%d"))
            except Exception as e:
                date_info = "无"
            extra_info = MEETING_COMMON_SLOT_INFO.replace("%meeting_record%", record_res).replace("%datetime_info%", date_info).replace("%slot_info%", str(slot_info)).replace("query", query)
            if not self.is_init:
                slot_info = self.meeting_slot_cache
            else:
                self.is_init = False
            if slot_info.get("record_id", ""):
                self.meeting_id = slot_info["record_id"]
        else:
            extra_info = "无"

        if scene_title in ["华院礼品领取", "华院礼品领取助手"]:
            if not self.first_apply:
                slot_info = self.gift_slot_cache
            else:
                self.first_apply = False

        if scene_title in ["华院报修助手"]:
            if not self.first_submit:
                slot_info = self.repair_slot_cache
            else:
                self.first_submit = False

        if scene_title in ["华院名片生成助手"]:
            if not self.first_namecard:
                slot_info = self.namecard_slot_cache
            else:
                self.first_namecard = False

        if scene_title in ["华院餐室预定助手"]:
            if not self.first_reserve:
                slot_info = self.dining_slot_cache
            else:
                self.first_reserve = False
            try:
                date_info = get_following_dates_as_string(datetime.today().strftime("%Y-%m-%d"))
            except Exception as e:
                date_info = "无"
            extra_info = DINING_SLOT_INFO.replace("%datetime_info%", date_info)

        prompt = f"""你是一个多轮对话任务中的实体维护助手，请根据现有的实体信息，当前对话dialogue，以及最新话术语句，对于实体信息进行更新维护，对于没有识别到的实体信息，保留其原有值。
        背景信息：今天的日期是{date}，是{weekday}。当前时间是{datetime.now()}。
        额外信息: \n{extra_info}。
        所有必须需要识别的实体信息如下：{processed_slot_config}。（注意，对于有候选值的实体，实体信息识别结果一定在候选值的范围中）
        注意如果在话术中识别到了以下实体：{optional_slot_config}。请将识别到的实体加入到slot_info中，但不要加入实体值为None的实体。
        当前的实体信息slot_info:{slot_info},请识别以下话术语句中的实体信息，并严格按照指令对slot_info进行更新，并返回更新后的slot_info内容。
        当前对话内容dialogue:{history[-2:]}
        话术:{query}。
        {SLOT_INDEX_INFO}
        注意，仅返回slot_info的dict即可，不要返回其他内容，更新后的slot_info：
        """

        if scene_title in ["华院礼品领取", "华院礼品领取助手", "华院报修助手", "华院名片生成助手"]:
            processed_slot_config.pop("is_valid", None)
            slot_info.pop("is_valid", None)
            if scene_title in ["华院礼品领取", "华院礼品领取助手"]:
                recommended_text = get_recommended_gift(
                    user_id="",
                    user_name="",
                    gift_category_map=self.gift_category_map,
                    generate_text=True,
                    **slot_info
                )
            else:
                recommended_text = ""
            history_for_remark = str(copy.deepcopy(history)[-6:])
            history = str(history[-2:])
            history = re.sub(r'https:\/\/[^\s]*?\.png', '', history)
            if scene_title == "华院礼品领取":
                prompt = f"""你是一个多轮对话任务中的实体维护助手，请根据现有的实体信息，当前对话dialogue，以及最新话术语句，对于实体信息进行更新维护，对于没有识别到的实体信息，保留其原有值。
                所有必须需要识别的实体信息如下：{processed_slot_config}，请严格按照以下指令：
                背景信息：今天的日期是{date}，是{weekday}。
                额外信息：{COMMON_GIFT_SLOT_INFO}
                注意，对于有候选值的实体，实体信息识别结果一定在候选值的范围中：
                此处gift_name_list中的礼品名称必须要在礼品名称候选范围中，礼品名称候选：
                {list(self.gift_id_map.keys())}
                在从礼品名称候选范围内选择用户提供的礼品名称时，请注意：
                    1. 礼品名称选择规则：
                        {GIFT_RULES}
                        user话术：{query}
                        当前所有礼品情况：
                        \n{self.gift_table}
    
                注意你需要维护gift_name_list和gift_number_list两个实体，这两个实体值都是列表，其中各个要素按照礼品名称-礼品数量一一对应。
                如果在话术中只提供了礼品名字，没有提供该礼品的数量，则将gift_number_list中的对应元素设置为0。
                注意在gift_number_list中，同一个礼品名字只能出现一次，请保证正确处理。
                
                注意判断对话dialogue中的情形:
                    1. 如果bot话术提到“礼品申领成功，请问您是否需要再预定其他礼品？”等类似表述，请必须忽略dialogue中bot话术礼品信息，严格按照当前的用户user话术进行slot_info信息更新。
                    2. gift增加：如果user话术提到需要领取额外礼品，如：“我还要xxx”，“我再领xxx”，“再来x个xxx”等，请务必在当前slot_info基础上进行更新，不要遗忘之前的slot_info状态。
                    3. gift删除：如果user话术提到“我不要xxx”，“xxx不要了”，请务必在当前实体信息slot_info的基础上进行更新，及时删除gift_name_list与gift_number_list中的对应元素。
                    4. gift修改：如果user话术提到“那我要xx吧”，“那我领xx”，“我要的是xxx，而不是xxx”（注意和“我要xxx”区分开）请仔细判断当前slot_info中的内容，结合user话术对gift_name_list与gift_number_list进行正确的更新。
                注意判断对话中的礼品推荐类型：
                    当前推荐的礼品类型和推荐礼品为：
                    \n{generate_gift_type(slot_info["gift_name_list"], self.gift_category_map)}
                    1. gift修改：请仔细参考当前所有礼品情况，如果user话术提到的礼品和推荐礼品相似，请直接根据推荐礼品对gift_name_list的对应元素进行替换，而不是增加一个额外的礼品名称，且保持原有的gift_number_list中的对应元素，不要做修改。
                        user话术：{query}
                        当前的gift_name_list: {slot_info["gift_name_list"]}
                        当前的gift_number_list: {slot_info["gift_number_list"]}
                    
                注意如果在话术中识别到了以下实体：{optional_slot_config}。请将识别到的实体加入到slot_info中，但不要加入实体值为None的实体。
                当前的实体信息slot_info:{slot_info},请识别以下话术语句中的实体信息，并严格按照指令对slot_info进行更新，并返回更新后的slot_info内容。
                当前对话内容dialogue:{history}
                话术:{query}。
                另外：
                    {SLOT_INDEX_INFO}
                注意，仅返回slot_info的dict即可，不要返回其他内容，更新后的slot_info：
            """
            if scene_title == "华院礼品领取助手":
                prompt = f"""你是一个礼品申领任务中的多轮对话实体维护助手，请根据现有的实体信息，当前对话dialogue，以及最新话术语句，对于实体信息进行更新维护，对于没有识别到的实体信息，保留其原有值。
                所有必须需要识别的实体信息如下：{processed_slot_config}，请严格按照以下指令：
                背景信息：今天的日期是{date}，是{weekday}。
                额外信息：{COMMON_GIFT_SLOT_INFO}

                注意你需要维护gift_name_list和gift_number_list两个实体，这两个实体值都是列表，其中各个要素按照礼品名称-礼品数量一一对应。
                如果在话术中只提供了礼品名称或类别，没有提供该礼品或者该类别的数量，则将gift_number_list中的对应元素设置为0（不要设置为1）。
                注意在gift_name_list中，同一个礼品名字只能出现一次，请保证正确处理。
                注意在gift_name_list中，需要根据以下需求更新礼品具体名称或是礼品类别，不一定更新（或填入的）的只有礼品具体名称。
                此处对gift_name_list与gift_number_list的维护需要严格遵守以下规则：
                    1. 请提取用户话术中提及的礼品名称或礼品类别，
                    判断其中的每一个礼品名称是属于礼品类别还是具体的礼品名称，注意只匹配礼品类型或礼品名称中表述完全一样的内容。
                        a. 礼品类别必须要在礼品类别候选范围中，礼品类别候选：
                            {list(set(self.gift_category_map.values()))}
                        b. 礼品具体名称必须要在礼品具体名称候选范围中，礼品名称候选：
                            {list(self.gift_id_map.keys())}
                        c. 必须确保匹配的礼品具体名称与礼品具体名称候选范围中的礼品名称保持完全一致：
                        d. 如果user话术中出现礼品类别，请优先进行匹配。(注意当user话术提到“客户红酒”、“公司红酒礼品有哪些库存”、“我要领红酒”类似这样的说法时，请仅填入“红酒”类别，不要填入具体的礼品名称与数量)
                        e. 注意如果user话术中没有出现任何礼品名称或类别，如“我要预定礼品”，“我要领礼品”，“100-200的礼品有哪些”等，请不要填入任何的gift_name_list和gift_number_list内容。
                        f. 注意如果user话术没有提到任何礼品信息。如“有哪些礼品”，“我这个月领过哪些礼品”等，请不要填入任何的gift_name_list和gift_number_list内容。
                        user话术：{query}
                    2. 请将user话术中提及的礼品类别名称与礼品名称以及它们对应的数量同步更新至gift_name_list于gift_number_list中的对应元素。
                        如果user在话术中只提供了礼品名称或类别，没有提供该礼品或者该类别的数量，则将gift_number_list中的对应元素设置为0（不要设置为1）。
                        如果user在话术中提供了“一个”，“一盒”，”一顶“等，请将gift_number_list中的对应元素正确地设置为1。
                礼品具体名称选择：在从礼品名称候选范围内选择用户提供的礼品名称时，请注意：
                    1. 礼品名称选择规则：
                        {GIFT_PICK_RULES}
                        user话术：{query}
                        当前所有礼品情况（包括名称、类别、价格、库存）：
                        \n{self.gift_table}

                注意判断对话dialogue中的情形:
                    1. 千万注意，如果bot话术提到“礼品申领成功“”请问您是否需要再预定其他礼品？”等类似话术，请必须忽略dialogue中bot话术礼品信息（即已经申领成功的礼品信息），严格按照当前的用户user话术进行slot_info信息更新。
                        当前user话术：{query}
                    2. gift增加：如果user话术提到需要领取额外礼品，如：“我还要xxx”，“我再领xxx”，“再来x个xxx”等，请务必在当前slot_info基础上进行更新，不要遗忘之前的slot_info状态。
                    3. gift删除：如果user话术提到“我不要xxx”，“xxx不要了”，请务必在当前实体信息slot_info的基础上进行更新，及时删除gift_name_list与gift_number_list中的对应元素。
                    4. gift修改：如果user话术提到“那我要xx吧”，“那我领xx”，“我要的是xxx，而不是xxx”（注意和“我要xxx”区分开）请仔细判断当前slot_info中的内容，结合user话术对gift_name_list与gift_number_list进行正确的更新。
                注意判断对话中的礼品推荐类型：
                    当前推荐的礼品类型和推荐礼品为：
                    \n{generate_gift_type(slot_info["gift_name_list"], self.gift_category_map)}                    
                    请参考以下规则：
                    1. gift修改：请仔细参考当前所有礼品情况，如果user话术提及具体的礼品名称在bot的推荐类型中，请直接根据推荐礼品对gift_name_list的对应元素进行替换（如直接替换掉gift_name_list中的礼品类别元素），而不是增加一个额外的礼品名称，且保持原有的gift_number_list中的对应元素，不要做修改。
                        user话术：{query}
                        当前的gift_name_list: {slot_info["gift_name_list"]}
                        当前的gift_number_list: {slot_info["gift_number_list"]}
                    请参考以下规则更新gift_name_list和gift_number_list中的元素：
                    1. gift修改：请仔细参考当前礼品推荐列表，请根据user话术与推荐礼品列表对gift_name_list的对应元素进行替换（如直接替换掉gift_name_list中的礼品类别元素），而不是增加一个额外的礼品名称，且保持原有的gift_number_list中的对应元素，不要做修改。
                        当前推荐的礼品推荐列表为：
                        \n{recommended_text}
                        如user表示需要选择“第三个”，“下面那个”，“下面的”，“倒数第二个”等等，请结合推荐列表排序，从推荐礼品列表中选择合适的礼品名称。
                        user话术：{query}

                注意如果在话术中识别到了以下实体：{optional_slot_config}。请将识别到的实体加入到slot_info中，但不要加入实体值为None的实体。
                当前的实体信息slot_info:{slot_info},请识别以下话术语句中的实体信息，并严格按照指令对slot_info进行更新，并返回更新后的slot_info内容。
                当前对话内容dialogue:{history}
                话术:{query}。
                另外：
                    {SLOT_INDEX_INFO}
                注意，仅返回slot_info的dict即可，禁止返回其他内容，更新后的slot_info：
                """

            if scene_title == "华院报修助手":
                prompt = f"""你是一个报修任务中的多轮对话实体维护助手，请根据现有的实体信息，当前对话dialogue，以及最新话术语句，对于实体信息进行更新维护，对于没有识别到的实体信息，保留其原有值。
                所有必须需要识别的实体信息如下：{processed_slot_config}，请严格按照以下指令：
                背景信息：今天的日期是{date}，是{weekday}。

                注意你需要维护item_list和remark这两个实体。
                注意在item_list中，同一个物品名字只能出现一次，请保证正确处理。
                注意在item_list中，需要根据以下需求报修物品的具体名称或是物品类别，不一定更新（或填入的）的只有物品具体名称。
                此处对item_list与remark的维护需要严格遵守以下规则：
                    1. 请提取用户话术中提及的报修物品名称或物品类别，
                    判断其中的每一个报修物品名称是属于物品类别还是具体的物品名称，注意只匹配物品类型或物品名称中表述完全一样的内容。
                        a. 报修物品类别必须要在物品类别候选范围中，物品类别候选：
                            {list(set(ITEM_CATEGORY_MAP_RECONSTRUCTED.keys()))}
                        b. 报修物品具体名称必须要在具体名称候选范围中，物品名称候选：
                            {list(ITEM_CATEGORY_MAP.keys())}
                        c. 必须确保匹配的报修物品具体类别与物品名称与候选范围中的物品类别与物品名称保持完全一致：
                        d. 如果user话术中出现报修物品类别，请优先进行匹配。(注意当user话术提到“厕所”、“吹干机坏了”、“洗手池坏了”类似这样的说法时，请仅填入“厕所”类别，不要填入具体的物品名称)
                            但是如果user话术中出现了报修物品，如“22楼男厕”，必须精准匹配“22楼男厕”并填入到item_list中。
                        e. 注意如果user话术中没有出现任何报修物品名称或类别，如“我要报修”，请不要填入任何的item_list内容。
                        user话术：{query}
                    2. 请必须注意user提及的物品是否准确唯一，例如：
                        如果user提及“22楼打印机坏了”，你应该只填入“打印机”实体，而不是猜测一个“22楼（生物实验室）打印机”；
                        同理，如果user提及“22楼冰箱没电”，你应该只填入“冰箱”实体，而不是猜测一个“22楼餐区冰箱”；
                        但如果user提及的物品是唯一的，两个例子：
                        a. 如user提及“楼下的打印机”，22楼只有“22楼（生物实验室）打印机”那就应该填入“22楼（生物实验室）打印机”
                        b. 如user提及“楼下的空调坏了”，22楼只有“22楼的空调”，那就应该填入准确的“22楼的空调”
                报修物品具体名称选择：在从报修物品名称候选范围内选择用户提供的物品名称时，请注意：
                    user话术：{query}
                    1. 物品名称选择规则：
                        {ITEM_PICK_RULES}
                    2. 以下是华院计算的会议室信息：
                        {MEETING_SLOT_EXTRA}
                        请结合会议室信息根据user话术来灵活选择报修物品。
                    3. 请注意对user表述的理解：“楼上”代表“23楼”，“楼下”代表“22楼”。

                在维护报修事由（remark）的过程中，请注意：
                    1. 请严格根据历史对话记录:
                        {history_for_remark}
                    将用户的报修事由以简洁、完整的语句更新至remark实体中（不要超过20个字）
                    一定要注意报修事由的完整性，不要遗忘之前已经存在保修事由

                注意判断对话dialogue中的情形:
                    1. 千万注意，如果bot话术提到“报修发起成功”，“请问您是否需要再发起其他报修申请？”等类似话术，请必须忽略dialogue中bot话术报修物品信息（即已经报修发起成功的信息），严格按照当前的用户user话术进行slot_info信息更新。
                        当前user话术：{query}
                    2. item增加：如果user话术提到需要报修额外物品，如：“我还要报修xxx”，“xxx也坏了”，等，请务必在当前slot_info基础上进行更新，不要遗忘之前的slot_info状态（包括item_list与remark）。
                    3. item删除：如果user话术提到“xxx好像没问题”，“xxx不要报修了”，请务必在当前实体信息slot_info的基础上进行更新，及时删除item_list中的对应元素。
                    4. item修改：如果user话术提到“xxx没问题，是xxx坏了”，（注意和“xxx坏了”区分开）请仔细判断当前slot_info中的内容，结合user话术对item_list进行正确的更新。

                注意如果在话术中识别到了以下实体：{optional_slot_config}。请将识别到的实体加入到slot_info中，但不要加入实体值为None的实体。
                当前的实体信息slot_info:{slot_info},请识别以下话术语句中的实体信息，并严格按照指令对slot_info进行更新，并返回更新后的slot_info内容。
                当前对话内容dialogue:{history}
                话术:{query}。
                另外：
                    {SLOT_INDEX_INFO}
                注意，仅返回slot_info的dict即可，禁止返回其他内容，更新后的slot_info：
                """
            if scene_title == "华院名片生成助手":
                prefill_slot_info = get_user_info(self.user_id)
                for k, v in prefill_slot_info.items():
                    if not slot_info.get(k, ''):
                        slot_info[k] = v
                prompt = f"""你是一个名片生成任务中的多轮对话实体维护助手，请根据现有的实体信息，当前对话dialogue，以及最新话术语句，对于实体信息进行更新维护，对于没有识别到的实体信息，保留其原有值。
                所有必须需要识别的实体信息如下：{processed_slot_config}，请严格按照以下指令：

                请将识别到的实体加入到slot_info中，但不要加入实体值为None的实体。
                当前的实体信息slot_info:{slot_info},请识别以下话术语句中的实体信息，并严格按照指令对slot_info进行更新，并返回更新后的slot_info内容。
                当用户提出需要修改职位中、英文名时，注意同步翻译、修改对应的职位英文名与中文名。
                当前对话内容dialogue:{history[-2:]}
                话术:{query}。
                {SLOT_INDEX_INFO}
                注意，仅返回slot_info的dict即可，不要返回其他内容，更新后的slot_info：
                """

            try:
                res = "".join(
                    [token for token in self.llm_for_ner.get_llm_res(query=prompt, temperature=0, do_sample=False)]
                )
            except Exception:
                res = "".join(
                    [token for token in self.llm_engine.get_llm_res(query=prompt, temperature=0, do_sample=False)]
                )

        elif scene_title in ["华院计算会议室预定", "华院餐室预定助手"]:
            try:
                res = "".join(
                    [token for token in self.llm_for_slot.get_llm_res(query=prompt, temperature=0, do_sample=False)]
                )
            except Exception:
                res = "".join(
                    [token for token in self.llm_engine.get_llm_res(query=prompt, temperature=0, do_sample=False)]
                )

        else:
            res = "".join([token for token in self.llm_engine.get_llm_res(query=prompt, temperature=0, do_sample=False)])
        
        try:
            # 简单后处理
            left = res.find("{")
            right = res.find("}")
            res = res[left:right+1]
            print("res: ", res)
            try:
                entities = eval(res)
            except Exception:
                entities = json.loads(res.strip())
            # 保留原slot_info键位固定，只更新值
            for key in entities:
                if key in slot_info and entities[key]:
                    slot_info[key] = entities[key]

            if scene_title in ["华院计算会议室预定"]:
                if not slot_info.get("date", ""):
                    slot_info["date"] = datetime.today().strftime('%Y-%m-%d')

            if scene_title in ["华院餐室预定助手"]:
                if not slot_info.get("remark", ""):
                    slot_info["remark"] = "无"

            entities = slot_info
            if scene_title in ["华院礼品领取", "华院礼品领取助手"]:
                gift_name_list = slot_info.get("gift_name_list", [])
                gift_number_list = slot_info.get("gift_number_list", [])
                if scene_title == "华院礼品领取":
                    zero_gifts = get_zero_quantity_gifts(gift_name_list, gift_number_list)
                    print("zero gifts: ", zero_gifts)
                    if not zero_gifts:
                        slot_info["is_valid"] = "True"
                    else:
                        slot_info["is_valid"] = None
                if scene_title == "华院礼品领取助手":
                    zero_gifts, uncleared_gifts = get_uncleared_gifts(gift_name_list, gift_number_list, self.gift_category_map)
                    print("zero gifts: ", zero_gifts)
                    print("uncleared category: ", uncleared_gifts)
                    if not zero_gifts and not uncleared_gifts:
                        slot_info["is_valid"] = "True"
                    else:
                        slot_info["is_valid"] = None
            if scene_title in ["华院报修助手"]:
                item_list = slot_info.get("item_list", [])
                uncleared_items = get_uncleared_items(item_list)
                print("uncleared category: ", uncleared_items)
                if not uncleared_items:
                    slot_info["is_valid"] = "True"
                else:
                    slot_info["is_valid"] = None

            if self.flow_slot_cache:
                self.flow_slot_cache = copy.deepcopy(slot_info)
            if scene_title in ["华院计算会议室预定"]:
                self.meeting_slot_cache = copy.deepcopy(slot_info)
            if scene_title in ["华院礼品领取", "华院礼品领取助手"]:
                self.gift_slot_cache = copy.deepcopy(slot_info)
            if scene_title in ["华院餐室预定助手"]:
                self.dining_slot_cache = copy.deepcopy(slot_info)
            if scene_title in ["华院报修助手"]:
                self.repair_slot_cache = copy.deepcopy(slot_info)
            if scene_title in ["华院名片生成助手"]:
                self.namecard_slot_cache = copy.deepcopy(slot_info)
        except Exception as e:
            print("entities exception: ", e)
            entities = "FAIL"

        print(f"prompt: {prompt}")
        print(f"llm response: {res}")
        print(f"processed response: {entities}")

        return entities

    def parse(self, history, query, scene_title, intent_config, slot_config=None, slot_info=None):
        """
        Parse query, return intent & entities.
        :param history:
        :param slot_info:
        :param query:
        :param scene_title:
        :param intent_config:
        :param slot_config:
        :return: intent and entities.
        """
        # intent =  self.parse_intent(query, scene_title, history, intent_config, slot_config)
        # entities = self.parse_entity(history, query, scene_title, slot_config, slot_info)

        print("*** 并行解析开始 ***")
        start_time = time.time()  # 记录总开始时间

        # 提交意图识别任务
        future_intent = self.executor.submit(
            self.parse_intent,
            query,
            scene_title,
            history,
            intent_config,
            slot_config
        )
        print(f"[{time.time() - start_time:.4f}s] 意图识别任务已提交")

        # 提交实体抽取任务
        future_entities = self.executor.submit(
            self.parse_entity,
            history,
            query,
            scene_title,
            slot_config,
            slot_info
        )
        print(f"[{time.time() - start_time:.4f}s] 实体抽取任务已提交")

        # --- 获取结果 ---
        # 注意：这里的 .result() 会阻塞，直到任务完成

        # 获取意图识别结果
        intent = future_intent.result()
        intent_time = time.time()
        print(f"[{intent_time - start_time:.4f}s] 意图识别任务完成")

        # 获取实体抽取结果
        entities = future_entities.result()
        entity_time = time.time()
        print(f"[{entity_time - start_time:.4f}s] 实体抽取任务完成")

        total_time = time.time() - start_time
        print(f"*** 并行解析结束，总耗时: {total_time:.4f}s ***")

        return {"query": query, "intent": intent, "entities": entities}

    def generate_response(self, history, scene_title, node_prompt, slot_config=None, slot_info=None):
        """
        Generate corresponding response from query by using certain prompt template.
        :param history:
        :param scene_title:
        :param node_prompt:
        :param slot_config:
        :param slot_info:
        :return:
        """
        processed_slot_config = {}
        for k, v in slot_config.items():
            each_slot_info = {"数据类型": v["dtype"], "实体描述": v["name"], "实体值样例": v["example"]}
            if v["options"]:
                each_slot_info["实体候选值"] = v["options"]
            processed_slot_config[k] = each_slot_info

        if scene_title in ["华院计算会议室预定"]:
            extra_info = MEETING_COMMON_RESPONSE_INFO
        else:
            extra_info = "无"

        node_prompt = node_prompt.replace("%slot_config%", str(processed_slot_config))
        node_prompt = node_prompt.replace("%slot_info%", str(slot_info))

        prompt = f"""
        你是一个由华院计算开发的{scene_title}多轮对话response回答生成助手，自我介绍时请参考上述内容，请参考当前对话dialogue以及当前的要求requirement，生成一段合适的最新bot话术。
        当最新的user话术为一个疑问句或是问题时，请必须优先简短的回答他的问题，回答问题后再衔接一段话术来满足requirement要求。
        要求requirement:{node_prompt}。
        额外信息: \n{extra_info}。
        最新的对话信息为(包括user和bot)：{history[-2:]}
        当最新的user提问需要获取当前的槽位信息，如'我提供了哪些信息'，请将目前的槽位信息告知用户：{str(slot_info)}。
        回答内容不要有额外的格式并要保证对话内容通顺，并且不要直接展示额外信息中的内容。请对bot最新回答进行生成:
        """

        print("***回答生成***")
        print(f"prompt: {prompt}")

        for token in self.llm_engine.get_llm_res(query=prompt, temperature=0, do_sample=True):
            yield token

    def generate_response_via_gpt(self, action_prompt, slot_config=None, slot_info=None):
        """
        Generate corresponding response from query by using certain *ACTION* prompt template via GPT.
        :param action_prompt:
        :param slot_config:
        :param slot_info:
        :return:
        """
        processed_slot_info = {slot_config[k]["name"]: v for k, v in slot_info.items()}
        prompt = action_prompt.replace("%slot_info%", str(processed_slot_info))

        print("***回答生成***")
        print(f"prompt: {prompt}")

        for token in self.llm_engine.get_gpt_res(query=prompt):
            yield token

    def generate_info_gather_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        实现并行流式输出：
        1. 并行开始图片生成和LLM文字生成。
        2. 立即流式返回LLM生成的文字。
        3. 在文字流结束后，等待图片生成完毕，然后返回图片URL。
        """

        print("*** 开始并行响应生成 ***")
        start_time = time.time()

        try:
            # --- 步骤1: 并行获取所有依赖数据 ---
            # 任务A：获取会议室情况（图片URL + 上下文文本）
            future_available_room = self.executor.submit(
                get_available_room,
                cur_user=self.user_name,
                **slot_info
            )

            # 任务B：获取用户的预定记录
            user_records = self.executor.submit(get_records, self.user_id, self.user_name)

            # 等待两个任务完成
            api_res_url, meeting_context = future_available_room.result()
            record_res = user_records.result() or "无"

            print(f"[{time.time() - start_time:.4f}s] 所有数据获取和图片渲染已在后台完成")

            # --- 步骤2: 构建Prompt并流式生成文本 ---
            meeting_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')

            # 使用从 get_available_room 获取的 meeting_context
            prompt = MEETING_GATHER_INFO.replace("%slot_config%", str(slot_config))
            prompt = prompt.replace("%slot_info%", str(slot_info))
            prompt = prompt.replace("%api_res%", "[IMAGE_PLACEHOLDER]")  # 仅为调试，LLM不再看到URL
            prompt = prompt.replace("%query%", str(history[-1:]))
            prompt = prompt.replace("%meeting_context%", meeting_context)
            prompt = prompt.replace("%record_res%", str(record_res))
            prompt = prompt.replace("%date%", str(meeting_date))
            prompt += f"\n{MEETING_COMMON_RESPONSE_INFO}"

            print(f"\n[{time.time() - start_time:.4f}s] 开始流式生成文本...")

            # 立即开始流式输出文本部分
            text_stream_started = False
            for token in self.llm_engine.get_llm_res(query=prompt):
                if not text_stream_started:
                    print(f"\n[{time.time() - start_time:.4f}s] LLM首个token返回，开始向用户传输")
                    text_stream_started = True
                yield token

            print(f"\n[{time.time() - start_time:.4f}s] 文本流式输出完成")

            # --- 步骤3: 在文本流结束后，附加图片URL ---
            if api_res_url and isinstance(api_res_url, str) and api_res_url.startswith('http'):
                image_markdown = f"\n\n{meeting_date}的会议室预定情况如下：\n![image]({api_res_url})"
                yield image_markdown
            else:
                yield f"\n\n会议室情况图片加载失败: {api_res_url}"

            print(f"\n*** 任务成功结束，总耗时: {time.time() - start_time:.4f}s ***")

        except Exception:
            error_message = f"\n\n处理时发生异常:\n{traceback.format_exc()}"
            print(error_message)
            yield error_message

    def generate_reservation_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        在失败路径中，先获取数据，然后流式生成文本，最后手动拼接图片URL。
        """
        print("*** 开始生成会议室预定响应 ***")
        start_time = time.time()

        # 步骤 1: 执行预定或修改操作
        slot_info["start_time"] = round_to_previous_half_hour(slot_info["start_time"])
        slot_info["end_time"] = round_to_half_hour_later(slot_info["end_time"])

        try:
            if not slot_info.get("record_id"):
                api_res = reserve(user_id=self.user_id, user_name=self.user_name, **slot_info)
            else:
                api_res = modify(user_id=self.user_id, user_name=self.user_name, **slot_info)
            is_successful = api_res.get("code") == 0
        except Exception as e:
            api_res = {"code": 999, "msg": f"API请求异常: {e}"}
            is_successful = False

        processed_slot_config = {k: {"数据类型": v["dtype"], "实体描述": v["name"]} for k, v in slot_config.items()}

        if is_successful:
            # --- 成功路径 ---
            self.is_succeed = True
            self.meeting_slot_cache = {k: None for k in slot_info.keys()}
            if api_res.get("data"):
                slot_info["record_id"] = api_res["data"]
            prompt = MEETING_SUCCESS_INFO.replace("%slot_config%", str(processed_slot_config)).replace("%slot_info%",
                                                                                                       str(slot_info))
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token
        else:
            # --- 失败路径 (采用“先获取数据，再流式+拼接”的模式) ---
            print(f"\n[{time.time() - start_time:.4f}s] 预定失败，开始获取最新会议室情况...")
            self.is_succeed = False

            try:
                # 步骤 2.1: 首先调用 get_available_room 并等待其完成
                api_res_url, meeting_context = get_available_room(
                    cur_user=self.user_name,
                    **slot_info
                )
                print(f"\n[{time.time() - start_time:.4f}s] 最新会议室数据获取完毕")

                # 步骤 2.2: 构建Prompt，让LLM只负责生成文本
                meeting_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')

                prompt = MEETING_FAIL_INFO.replace("%query%", str(history[-1:]))
                prompt = prompt.replace("%api_res%", str(api_res))
                prompt = prompt.replace("%meeting_context%", meeting_context)
                prompt = prompt.replace("%slot_config%", str(processed_slot_config))
                prompt = prompt.replace("%slot_info%", str(slot_info))

                print(f"**回答生成**\n{prompt}")

                # 步骤 2.3: 流式生成文本部分
                print(f"\n[{time.time() - start_time:.4f}s] 开始流式生成失败响应文本...")
                for token in self.llm_engine.get_llm_res(query=prompt):
                    yield token

                # 步骤 2.4: 在文本流结束后，手动拼接并追加图片URL
                if api_res_url and isinstance(api_res_url, str) and api_res_url.startswith('http'):
                    image_markdown = f"\n\n以下是 {meeting_date} 的会议室预定情况：\n![image]({api_res_url})\n请问您是否需要修改本次会议室预定信息？"
                    yield image_markdown
                else:
                    yield f"\n\n会议室情况图片加载失败: {api_res_url}"

            except Exception as e:
                error_message = f"\n\n处理失败响应时发生异常:\n{traceback.format_exc()}"
                print(error_message)
                yield error_message

        print(f"\n*** 预定响应流程结束，总耗时: {time.time() - start_time:.4f}s ***")

    def generate_update_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        if not slot_info["record_id"]:
            api_res = "没有找到可更新的会议预定记录"
            action_prompt = MEETING_RECORD_MISSING_INFO
            self.is_succeed = False
        else:
            api_res = modify(user_id=self.user_id, user_name=self.user_name, **slot_info)
            if api_res["code"] == 0:
                self.is_succeed = True
            else:
                self.is_succeed = False

        if self.is_succeed and isinstance(api_res, dict):
            self.meeting_slot_cache = {k: None for k in slot_info.keys()}
            if api_res["data"]:
                slot_info["record_id"] = api_res["data"]

        try:
            record_res = get_records(self.user_id, self.user_name)
        except Exception as e:
            record_res = e

        processed_slot_config = {}
        for k, v in slot_config.items():
            each_slot_info = {"数据类型": v["dtype"], "实体描述": v["name"], "实体值样例": v["example"]}
            if v["options"]:
                each_slot_info["实体候选值"] = v["options"]
            processed_slot_config[k] = each_slot_info

        action_prompt = action_prompt.replace("%slot_config%", str(processed_slot_config))
        action_prompt = action_prompt.replace("%slot_info%", str(slot_info))
        action_prompt = action_prompt.replace("%api_response%", str(api_res))
        action_prompt = action_prompt.replace("%record_response%", record_res)

        if self.is_succeed:
            self.meeting_slot_cache = {k: None for k in slot_info.keys()}

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_meeting_cancel_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        if not slot_info["record_id"]:
            api_res = "没有找到可更新的会议预定记录"
            action_prompt = MEETING_CANCEL_FAIL_INFO
            self.is_succeed = False
        else:
            api_res = cancel(**slot_info)
            if api_res["code"] == 0:
                self.is_succeed = True
            else:
                self.is_succeed = False

        try:
            record_res = get_records(self.user_id, self.user_name)
        except Exception as e:
            record_res = e

        action_prompt = action_prompt.replace("%api_response%", str(api_res))
        action_prompt = action_prompt.replace("%record_response%", record_res)

        if self.is_succeed:
            self.meeting_slot_cache = {k: None for k in slot_info.keys()}

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_meeting_record_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        并行获取数据，然后流式生成文本，最后手动拼接图片URL。
        """
        print("*** 开始生成会议记录响应 ***")
        start_time = time.time()

        try:
            # --- 步骤1: 并行获取所有依赖数据 ---
            # 任务A: 获取用户的预定记录
            future_records = self.executor.submit(get_records, self.user_id, self.user_name)

            # 任务B: 获取会议室情况（图片URL + 上下文文本）
            future_available_room = self.executor.submit(
                get_available_room,
                cur_user=self.user_name,
                **slot_info
            )

            # 等待两个任务完成
            api_res = future_records.result()
            available_res, meeting_context = future_available_room.result()
            print(f"[{time.time() - start_time:.4f}s] 所有数据获取和图片渲染已在后台完成")

            # --- 步骤2: 在文本流结束后，手动拼接并追加图片URL ---
            meeting_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')
            if available_res and isinstance(available_res, str) and available_res.startswith('http'):
                image_markdown = f"以下是 {meeting_date} 的会议室预定情况：\n![image]({available_res})"
                yield image_markdown
            else:
                yield f"\n\n会议室情况图片加载失败: {available_res}"

            # --- 步骤3: 构建Prompt并流式生成文本 ---
            # 从Prompt模板中移除关于图片URL的部分，让LLM只专注生成文本
            prompt = MEETING_RECORD_INFO.replace("%record_res%", str(api_res))
            prompt = prompt.replace("%query%", str(history[-1:]))
            prompt = prompt.replace("%meeting_context%", meeting_context)

            print(f"\n[{time.time() - start_time:.4f}s] 开始流式生成文本...")

            # 立即开始流式输出文本部分
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token

            print(f"\n[{time.time() - start_time:.4f}s] 文本流式输出完成")

            print(f"\n*** 任务成功结束，总耗时: {time.time() - start_time:.4f}s ***")

        except Exception:
            error_message = f"\n\n处理时发生异常:\n{traceback.format_exc()}"
            print(error_message)
            yield error_message

    # def generate_gift_init_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
    #     try:
    #         init_res = get_gift_id(self.user_id, self.user_name)
    #     except Exception as e:
    #         init_res = f"异常：{str(e)}"
    #
    #     if isinstance(init_res, dict):
    #         self.gift_id_map = copy.deepcopy(init_res["gift_id_map"])
    #         self.gift_category_map = copy.deepcopy(init_res["gift_category_map"])
    #         self.gift_table = copy.deepcopy(init_res["gift_table"])
    #         init_res = "成功"
    #     action_prompt = action_prompt.replace("%init_res%", str(init_res))
    #     print("***回答生成***")
    #     print(f"action prompt: {action_prompt}")
    #     for token in self.llm_engine.get_llm_res(query=action_prompt):
    #         yield token

    def init_gift_data(self):
        """
        【新方法】一个纯粹的、同步的数据初始化方法。
        它不调用LLM，不产生流式输出，只负责加载数据并更新自身状态。
        """
        print("--- Running synchronous gift data initialization ---")
        try:
            # 这个 get_gift_id 方法只进行数据查询和处理，是同步的
            init_res = get_gift_id(self.user_id, self.user_name)
            if isinstance(init_res, dict):
                self.gift_id_map = copy.deepcopy(init_res["gift_id_map"])
                self.gift_category_map = copy.deepcopy(init_res["gift_category_map"])
                self.gift_table = copy.deepcopy(init_res["gift_table"])
                print("--- Gift data initialized successfully ---")
            else:
                 print(f"--- Gift data initialization failed: {init_res} ---")
        except Exception as e:
            print(f"--- Gift data initialization failed with exception: {e} ---")

    def generate_gift_info_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        gift_name_list = slot_info.get("gift_name_list", [])
        gift_number_list = slot_info.get("gift_number_list", [])
        zero_gifts = get_zero_quantity_gifts(gift_name_list,gift_number_list)
        gift_to_ask = "无" if not zero_gifts else "，".join(zero_gifts)
        gift_options = list(self.gift_id_map.keys())

        if not zero_gifts:
            self.is_valid = True
            slot_info["is_valid"] = True

        try:
            full_stock = get_gift_stocks(
                user_id=self.user_id,
                user_name=self.user_name,
                **{k: v for k, v in slot_info.items() if k in ["price_max", "price_min", "stock_min"]}
            )
        except Exception as e:
            full_stock = e

        try:
            stock_res = get_filtered_gift(
                user_id="",
                user_name="",
                gift_category_map=self.gift_category_map,
                **slot_info
            )
        except Exception as e:
            stock_res = e

        try:
            record_res = get_gift_records(
                user_id=self.user_id,
                user_name=self.user_name,
                **{k: v for k, v in slot_info.items() if k in ["record_start_date"]}
            )
        except Exception as e:
            record_res = e

        action_prompt += STOCK_QUERY_INFO

        history = history[-1:]

        slot_for_show = {
            k: v for k, v in slot_info.items() if k not in ["price_max", "price_min", "stock_min", "record_start_date"]
        }
        config_for_show = {
            k: v for k, v in slot_config.items() if k not in ["price_max", "price_min", "stock_min", "record_start_date"]
        }

        action_prompt = action_prompt\
            .replace("%slot_config%", str(config_for_show))\
            .replace("%slot_info%", str(slot_for_show))\
            .replace("%gift_to_ask%", gift_to_ask)\
            .replace("%gift_options%", "，".join(gift_options))\
            .replace("%gift_rules%", GIFT_RULES) \
            .replace("%full_stock%", str(full_stock))\
            .replace("%stock_res%", str(stock_res))\
            .replace("%record_res%", str(record_res))\
            .replace("%history%", str(history))

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_gift_clarify_response_new(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        并行获取所有可能的数据，然后根据业务逻辑选择性地流式输出文本和拼接图片。
        """
        print("*** 开始生成礼品澄清响应 ***")
        start_time = time.time()

        try:
            # --- 步骤1: 并行获取所有可能需要的数据 ---

            # 任务A: 获取“全部库存”图片
            future_full_stock = self.executor.submit(
                get_gift_stocks,
                user_id=self.user_id,
                user_name=self.user_name,
                **{k: v for k, v in slot_info.items() if k in ["price_max", "price_min", "stock_min"]}
            )

            # 任务B: 获取“推荐礼品”图片
            future_recommended_stock = self.executor.submit(
                get_recommended_gift,
                user_id="",
                user_name="",
                gift_category_map=self.gift_category_map,
                **slot_info
            )

            # 任务C: 获取礼品申领记录
            future_records = self.executor.submit(
                get_gift_records,
                user_id=self.user_id,
                user_name=self.user_name,
                **{k: v for k, v in slot_info.items() if k in ["record_start_date"]}
            )

            # --- 步骤2: 在主线程中计算业务逻辑所需变量 ---
            gift_name_list = slot_info.get("gift_name_list", [])
            gift_number_list = slot_info.get("gift_number_list", [])
            if not gift_name_list: gift_name_list = []
            if not gift_number_list: gift_number_list = []

            zero_gifts, uncleared_gifts = get_uncleared_gifts(gift_name_list, gift_number_list, self.gift_category_map)
            zero_gift_to_ask = "无" if not zero_gifts else "，".join(zero_gifts)
            category_to_ask = "无" if not uncleared_gifts else "，".join(uncleared_gifts)

            # --- 步骤3: 等待后台任务完成 ---
            full_stock_url = future_full_stock.result()
            recommended_stock_url = future_recommended_stock.result()
            record_res = future_records.result()
            print(f"[{time.time() - start_time:.4f}s] 所有数据获取和图片渲染已在后台完成")

            # --- 步骤4: 根据业务逻辑选择使用哪个图片URL和构建Prompt ---
            final_image_url = None
            image_description = ""

            # 决定展示哪个图
            if uncleared_gifts:
                final_image_url = recommended_stock_url
                image_description = "以下是根据您已选择礼品的推荐结果："
            elif not gift_name_list or "查询" in str(history[-1:]):  # 简化判断逻辑
                final_image_url = full_stock_url
                image_description = "目前全部礼品库存信息为："

            # 构建一个不含图片占位符的Prompt
            prompt = f"""
            你是华院计算礼品申领助手，请根据以下信息生成回复：
            - 当前还未提供数量的礼品有：{zero_gift_to_ask}
            - 当前需要进一步明确的礼品类型有：{category_to_ask}
            - 用户的申领记录查询结果：{record_res}
            - 用户的最新话术：{history[-1:]}

            请执行以下任务：
            1. 如果有需要明确的礼品类型（{category_to_ask}不为"无"），请引导用户选择具体的礼品，例如：“您需要哪种{category_to_ask}呢？”
            2. 如果有需要提供数量的礼品（{zero_gift_to_ask}不为"无"），请询问用户需要的数量，例如：“您提到的{zero_gift_to_ask}需要多少件呢？”
            3. 如果用户既没有提供礼品，也没有明确类型，请询问用户：“您需要申领哪些礼品？”
            4. 如果用户的话术是查询申领记录，请根据查询结果（{record_res}）进行回复。
            
            请将以上几点自然地组织成一段通顺的对话。
            注意：当用户的话术没有涉及到查询申领记录时，禁止输出有关申领记录的内容。
            """

            # --- 步骤5: 流式生成文本，并拼接最终选定的图片 ---
            print(f"[{time.time() - start_time:.4f}s] 开始流式生成文本...")
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token
            print(f"[{time.time() - start_time:.4f}s] 文本流式输出完成")

            if final_image_url and isinstance(final_image_url, str) and final_image_url.startswith('http'):
                image_markdown = f"\n\n{image_description}\n![礼品信息]({final_image_url})"
                yield image_markdown
            elif final_image_url:
                yield f"\n\n礼品图片加载失败: {final_image_url}"

            print(f"*** 礼品澄清响应流程结束，总耗时: {time.time() - start_time:.4f}s ***")

        except Exception as e:
            error_message = f"\n\n处理礼品澄清响应时发生异常:\n{traceback.format_exc()}"
            print(error_message)
            yield error_message

    # def generate_gift_clarify_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
    #     gift_name_list = slot_info.get("gift_name_list", [])
    #     gift_number_list = slot_info.get("gift_number_list", [])
    #     if not gift_name_list:
    #         gift_name_list = []
    #     if not gift_number_list:
    #         gift_number_list = []
    #     zero_gifts, uncleared_gifts = get_uncleared_gifts(gift_name_list, gift_number_list, self.gift_category_map)
    #
    #     slot_info_for_show = {}
    #
    #     for gift_name, gift_number in zip(gift_name_list, gift_number_list):
    #         if gift_name not in uncleared_gifts and gift_number not in [0, "0"]:
    #             slot_info_for_show[gift_name] = gift_number
    #
    #     zero_gift_to_ask = "无" if not zero_gifts else "，".join(zero_gifts)
    #     category_to_ask = "无" if not uncleared_gifts else "，".join(uncleared_gifts)
    #     gift_options = list(self.gift_id_map.keys())
    #
    #     if not zero_gifts:
    #         self.is_valid = True
    #         slot_info["is_valid"] = True
    #
    #     try:
    #         full_stock = get_gift_stocks(
    #             user_id=self.user_id,
    #             user_name=self.user_name,
    #             **{k: v for k, v in slot_info.items() if k in ["price_max", "price_min", "stock_min"]}
    #         )
    #     except Exception as e:
    #         full_stock = e
    #     try:
    #         stock_res = get_recommended_gift(
    #             user_id="",
    #             user_name="",
    #             gift_category_map=self.gift_category_map,
    #             **slot_info
    #         )
    #     except Exception as e:
    #         stock_res = e
    #     try:
    #         record_res = get_gift_records(
    #             user_id=self.user_id,
    #             user_name=self.user_name,
    #             **{k: v for k, v in slot_info.items() if k in ["record_start_date"]}
    #         )
    #     except Exception as e:
    #         record_res = e
    #
    #     action_prompt = f"""
    #     你是华院计算礼品申领助手，你需要收集以下信息来完成礼品预定信息收集：%slot_config%
    #     当前这些槽位的信息：%slot_info%。
    #     请注意判断gift_number_list中的内容，
    #     请按照指令生成以下几部分答复：
    #     1. 引导用户提供还未提供礼品数量的礼品数量信息，按照“您xx（礼品名称）礼品需要多少件？”这样的话术引导。
    #         当前还没有提供礼品数量信息的礼品为：{zero_gift_to_ask}
    #         a. 礼品名称一定在候选值的范围中，候选范围为：{gift_options}。请适当引导用户，但不要输出候选范围内的全部礼品名称。
    #         b. 进行提问时不要引导分别用户提供礼品名字与礼品数量的列表，直接提供礼品名字和对应的数量即可，不要过多举例提示用户。
    #         c. 如果没有当前还需要提供礼品数量信息的礼品，则不要输出任何该项内容（不要输出“无”）。
    #     2. 当前未明确的礼品类型为：{category_to_ask}，
    #         引导用户提供还未明确的礼品类型（如有），按照“您需要哪种xx（礼品类型）？“这样的话术引导，
    #         并按照展示规范展示礼品的推荐信息。注意：
    #         a. 如果涉及到多个未明确的礼品类型，请在一句话中进行引导，不要分成多点，如“您需要哪种xx和哪种xx”。
    #         b. 如果没有未明确的礼品类型，则不要输出任何该项内容（不要输出“无”）。
    #     3. 如果用户还未提供任何礼品名称(gift_name_list为空)，则询问“您需要申领哪些礼品？”，并按照展示规范展示全部礼品的库存情况。
    #     4. 请根据user的话术来展示礼品库存情况或礼品申领记录：
    #         user话术：{history[-1:]}
    #         a. 如果user提到“查询礼品库存情况”，“我领过哪些礼品”等类似话术（注意不包括“礼品中有哪几种红酒”这样的话术）,向用户展示全部礼品的库存情况。
    #             注意，当user提到申领某种礼品，或者目前存在未明确的礼品类型时，禁止向用户展示全部礼品的库存情况。
    #         b. 请如果user提到“我这周申领了哪些礼品”，“我申领过哪些礼品”，向用户展示礼品申领记录（但千万不要展示礼品库存信息）：注意如果user没有提到这些话术，则不要展示这部分内容。
    #             以下是一个礼品申领记录查询api的响应结果：
    #             %record_res%
    #         如果响应内容为正常数据，请将这些礼品申领记录按markdown表格形式向用户展示（列名分别为“记录id”，“记录时间”，“礼品”，“数量”，“总价（元）”），并在展示之前根据用户提问说明“您的申领记录如下...”，同时告知用户申领礼品的总价值；
    #         如果响应内容异常(注意异常不包括申领记录为空的情况)，请向用户反馈。
    #     展示内容规范，根据上述的答复内容规则，从以下展示内容中选取合适的展示内容：
    #     1. 全部礼品的库存情况展示规范：
    #         全部礼品的库存情况API响应内容:
    #             %full_stock%
    #         如果响应内容为一般正常图片url，以：
    #             “目前全部礼品库存信息为”
    #             ![image](图片url)
    #         形式告知用户现有的礼品库存信息，注意不要遗漏图片url前的![image]符号，图片url以圆括号包裹。
    #         如果响应内容表示调用失败，请告知失败原因。注意不要在告知内容中包含'API调用'等类似表述。如当前没有库存信息内容，则不要输出额外信息。
    #     2. 礼品推荐信息的展示规范
    #         礼品推荐信息的API响应内容：
    #             %stock_res%
    #         如果响应内容为一般正常图片url，以：
    #             “以下是根据您已选择礼品的推荐结果”
    #             ![image](图片url)
    #         形式告知用户推荐礼品信息，注意不要遗漏图片url前的![image]符号，图片url以圆括号包裹。
    #         如果响应内容表示调用失败，请告知失败原因。注意不要在告知内容中包含'API调用'等类似表述。如当前没有库存信息内容，则不要输出额外信息。
    #     最新的对话信息dialogue:
    #     %history%
    #     生成的答复内容中必须包含礼品库存信息或礼品推荐信息展示内容（两者同时最多只会展示一个，如用户表示“不需要了”，则不要展示礼品库存信息或礼品推荐信息），不要遗漏。
    #     """
    #
    #     history = history[-1:]
    #
    #     slot_for_show = {
    #         k: v for k, v in slot_info.items() if k not in ["price_max", "price_min", "stock_min", "record_start_date"]
    #     }
    #     config_for_show = {
    #         k: v for k, v in slot_config.items() if k not in ["price_max", "price_min", "stock_min", "record_start_date"]
    #     }
    #
    #     action_prompt = action_prompt\
    #         .replace("%slot_config%", str(config_for_show))\
    #         .replace("%slot_info%", str(slot_for_show))\
    #         .replace("%gift_options%", "，".join(gift_options))\
    #         .replace("%gift_rules%", GIFT_RULES) \
    #         .replace("%full_stock%", str(full_stock))\
    #         .replace("%stock_res%", str(stock_res))\
    #         .replace("%record_res%", str(record_res))\
    #         .replace("%history%", str(history))
    #
    #     print("***回答生成***")
    #     print(f"action prompt: {action_prompt}")
    #     for token in self.llm_engine.get_llm_res(query=action_prompt):
    #         yield token

    def generate_gift_modify_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        processed_slot_config = {}
        for k, v in slot_config.items():
            each_slot_info = {"数据类型": v["dtype"], "实体描述": v["name"], "实体值样例": v["example"]}
            if v["options"]:
                each_slot_info["实体候选值"] = v["options"]
            processed_slot_config[k] = each_slot_info
        processed_slot_config.pop("is_valid", None)
        slot_for_show = copy.deepcopy(slot_info)
        slot_for_show.pop("is_valid", None)

        try:
            full_stock = get_gift_stocks(user_id=self.user_id, user_name=self.user_name, **slot_info)
        except Exception as e:
            full_stock = e

        processed_slot_config.pop("price_max", None)
        processed_slot_config.pop("price_min", None)
        processed_slot_config.pop("stock_min", None)
        processed_slot_config.pop("record_start_date", None)

        slot_for_show.pop("price_max", None)
        slot_for_show.pop("price_min", None)
        slot_for_show.pop("stock_min", None)
        slot_for_show.pop("record_start_date", None)

        try:
            stock_res = get_filtered_gift(
                user_id=self.user_id,
                user_name=self.user_name,
                gift_category_map=self.gift_category_map,
                **slot_info
            )
        except Exception as e:
            stock_res = e

        action_prompt = """
        请按照如下指令输出三部分内容（不需要输出内容标题）：
        1. 向用户展示当前已收集到的礼品申领信息。当前已经收集到了礼品相关实体信息：%slot_info%。请将相关实体信息以友好的方式按照Markdown格式（不需要加粗）分点展示给用户，并将每项礼品进行编号（不要以json形式）；
        2. 请根据当前对话信息的user话术判断选择合适的礼品库存信息向用户展示：
            a. 如果user提到“查看当前的礼品库存”，“我可以领取哪些礼品”，“我还可以领取哪些礼品”请展示全部的礼品库存信息API响应内容: 
                %full_stock%
            b. 如果user提到了领取其他礼品，则向用户展示用户所需类别的礼品库存信息的API响应内容：
                %stock_res%
        注意，库存信息的展示方式：
        如果响应内容为一般为正常图片url，以：
        “目前全部礼品库存信息为”或是“根据您要申领的礼品类型，当前礼品信息为”
        ![image](图片url)
        形式告知用户现有的礼品库存信息，注意不要遗漏图片url前的![image]符号，图片url以圆括号包裹。
        3. 和用户确认礼品领取信息是否还需要进行修改：按照“**请您确认礼品申领信息是否需要修改**”这样的话术（仅确认修改，不要输出其他内容）。
        当前的对话信息为：
        %dialogue%
        """

        action_prompt = action_prompt.replace("%slot_config%", str(processed_slot_config))
        action_prompt = action_prompt.replace("%slot_info%", str(slot_for_show))
        action_prompt = action_prompt.replace("%full_stock%", str(full_stock))
        action_prompt = action_prompt.replace("%stock_res%", str(stock_res))
        action_prompt = action_prompt.replace("%dialogue%", str(history[-2:]))

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_get_gift_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        processed_slot_config = {}
        for k, v in slot_config.items():
            each_slot_info = {"数据类型": v["dtype"], "实体描述": v["name"], "实体值样例": v["example"]}
            if v["options"]:
                each_slot_info["实体候选值"] = v["options"]
            processed_slot_config[k] = each_slot_info
        processed_slot_config.pop("is_valid", None)
        slot_for_show = copy.deepcopy(slot_info)
        slot_for_show.pop("is_valid", None)

        try:
            apply_res = apply_for_gift(
                gift_id_map=self.gift_id_map,
                user_id=self.user_id,
                user_name=self.user_name,
                **slot_info
            )
        except Exception as e:
            apply_res = e

        if apply_res == "success":
            action_prompt = action_prompt.replace("%gift_prompt%", GIFT_SUCCESS_PROMPT)
            self.gift_slot_cache = {k: None for k in slot_info.keys()}
        elif isinstance(apply_res, list):
            try:
                stock_res = get_gift_stocks(user_id=self.user_id, user_name=self.user_name, **{})
            except Exception as e:
                stock_res = e
            action_prompt = action_prompt.replace("%gift_prompt%", GIFT_OUT_OF_STOCK_PROMPT)
            action_prompt = action_prompt.replace("%gift_list%", "，".join(apply_res))
            action_prompt = action_prompt.replace("%stock_res%", str(stock_res))
        else:
            action_prompt = action_prompt.replace("%gift_prompt%", GIFT_FAIL_PROMPT)
            action_prompt = action_prompt.replace("%api_res%", str(apply_res))

        action_prompt = action_prompt.replace("%slot_config%", str(processed_slot_config))
        action_prompt = action_prompt.replace("%slot_info%", str(slot_for_show))

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_gift_query_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        try:
            record_res = get_gift_records(
                user_id=self.user_id,
                user_name=self.user_name,
                **slot_info
            )
        except Exception as e:
            record_res = e

        slot_for_show = {k: v for k, v in slot_info.items() if k in ["gift_name_list", "gift_number_list"]}

        action_prompt = action_prompt.replace("%api_res%", str(record_res))\
            .replace("%slot_info%", str(slot_for_show))

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_gift_stock_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        try:
            stock_res = get_gift_stocks(user_id=self.user_id, user_name=self.user_name, **slot_info)
        except Exception as e:
            stock_res = e

        # self.gift_slot_cache = {k: None for k in slot_info.keys()}
        slot_for_show = {k: v for k, v in slot_info.items() if k in ["gift_name_list", "gift_number_list"]}

        action_prompt = action_prompt\
            .replace("%slot_info%", str(slot_for_show))\
            .replace("%stock_res%", str(stock_res))

        print("***回答生成***")
        print(f"action prompt: {action_prompt}")
        for token in self.llm_engine.get_llm_res(query=action_prompt):
            yield token

    def generate_dining_query_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        dining_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')
        record_text, available_headcount = get_dining_record(dining_date=dining_date, user_id=self.user_id)

        date, weekday = get_date()
        date_info = get_following_dates_as_string(datetime.today().strftime("%Y-%m-%d"))

        prompt = DINING_QUERY_INFO.replace("%slot_config%", str(slot_config))
        prompt = prompt.replace("%slot_info%", str(slot_info))
        prompt = prompt.replace("%query%", str(history[-1:]))
        prompt = prompt.replace("%user%", self.user_name)
        prompt = prompt.replace("%dining_context%", record_text)
        prompt = prompt.replace("%today%", date).replace("%weekday%", weekday).replace("%datetime_info%", date_info)
        prompt = prompt.replace("%date%", str(dining_date))
        prompt = prompt.replace("%hc_remains%", str(available_headcount))

        for token in self.llm_engine.get_llm_res(query=prompt):
            yield token

    def generate_dining_info_gather_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        dining_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')
        record_text, available_headcount = get_dining_record(dining_date=dining_date, user_id=self.user_id)

        date, weekday = get_date()
        date_info = get_following_dates_as_string(datetime.today().strftime("%Y-%m-%d"))

        prompt = DINING_GATHER_INFO.replace("%slot_config%", str(slot_config))
        prompt = prompt.replace("%slot_info%", str(slot_info))
        prompt = prompt.replace("%query%", str(history[-1:]))
        prompt = prompt.replace("%user%", self.user_name)
        prompt = prompt.replace("%dining_context%", record_text)
        prompt = prompt.replace("%today%", date).replace("%weekday%", weekday).replace("%datetime_info%", date_info)
        prompt = prompt.replace("%date%", str(dining_date))
        prompt = prompt.replace("%hc_remains%", str(available_headcount))
        prompt += f"\n{MEETING_COMMON_RESPONSE_INFO}"

        for token in self.llm_engine.get_llm_res(query=prompt):
            yield token

    def generate_reserve_dining_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        print("*** 开始餐室预定响应 ***")
        start_time = time.time()

        slot_info["start_time"] = round_to_previous_half_hour(slot_info["start_time"])

        try:
            api_res = reserve_dining(user_id=self.user_id, user_name=self.user_name, **slot_info)
            is_successful = api_res.get("code") == 0
        except Exception as e:
            api_res = {"code": 999, "msg": f"API请求异常: {e}"}
            is_successful = False

        processed_slot_config = {k: {"数据类型": v["dtype"], "实体描述": v["name"]} for k, v in slot_config.items()}

        if is_successful:
            # --- 成功路径 ---
            self.is_good = True
            self.dining_slot_cache = {k: None for k in slot_info.keys()}
            prompt = DINING_SUCCESS_INFO\
                .replace("%slot_config%", str(processed_slot_config))\
                .replace("%slot_info%", str(slot_info))
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token
        else:
            # --- 失败路径 ---
            print(f"\n[{time.time() - start_time:.4f}s] 预定失败，开始获取餐室预定情况...")
            self.is_good = False

            try:
                # 步骤 2.1: 首先调用 get_available_room 并等待其完成
                dining_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')
                record_text, _ = get_dining_record(dining_date=dining_date, user_id=self.user_id)
                print(f"\n[{time.time() - start_time:.4f}s] 最新订餐数据获取完毕")

                # 步骤 2.2: 构建Prompt，让LLM只负责生成文本
                prompt = DINING_FAIL_INFO.replace("%query%", str(history[-1:]))
                prompt = prompt.replace("%user%", self.user_name)
                prompt = prompt.replace("%api_res%", str(api_res))
                prompt = prompt.replace("%dining_context%", record_text)
                prompt = prompt.replace("%slot_config%", str(processed_slot_config))
                prompt = prompt.replace("%slot_info%", str(slot_info))

                print(f"**回答生成**\n{prompt}")

                # 步骤 2.3: 流式生成文本部分
                print(f"\n[{time.time() - start_time:.4f}s] 开始流式生成失败响应文本...")
                for token in self.llm_engine.get_llm_res(query=prompt):
                    yield token

            except Exception as e:
                error_message = f"\n\n处理失败响应时发生异常:\n{traceback.format_exc()}"
                print(error_message)
                yield error_message

        print(f"\n*** 预定响应流程结束，总耗时: {time.time() - start_time:.4f}s ***")

    def generate_dining_confirm_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        dining_date = slot_info.get("date") or datetime.today().strftime('%Y-%m-%d')
        record_text, available_headcount = get_dining_record(dining_date=dining_date, user_id=self.user_id)
        processed_slot_config = {k: {"数据类型": v["dtype"], "实体描述": v["name"]} for k, v in slot_config.items()}

        prompt = DINING_CONFIRM_INFO.replace("%slot_config%", str(processed_slot_config))
        prompt = prompt.replace("%slot_info%", str(slot_info))
        prompt = prompt.replace("%query%", str(history[-1:]))
        prompt = prompt.replace("%user%", self.user_name)
        prompt = prompt.replace("%dining_context%", record_text)
        prompt = prompt.replace("%date%", str(dining_date))
        prompt = prompt.replace("%hc_remains%", str(available_headcount))

        print(prompt)

        for token in self.llm_engine.get_llm_res(query=prompt):
            yield token

    def generate_repair_info_gather_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        print("*** 开始报修澄清响应 ***")
        start_time = time.time()
        try:
            item_list = slot_info.get("item_list", [])
            if not item_list: item_list = []

            uncleared_items = get_uncleared_items(item_list)
            category_to_ask = "无" if not uncleared_items else "，".join(uncleared_items)

            recommend_item_text = ""
            if uncleared_items:
                for item in uncleared_items:
                    recommend_item = ITEM_CATEGORY_MAP_RECONSTRUCTED.get(item, [])
                    if not recommend_item or item in ["灯", "会议室屏幕"]:
                        recommend_item = "无"
                    recommend_item_text += f"{item}: {str(recommend_item)}\n"

            prompt = f"""
            你是华院计算报修助手，请根据以下信息生成回复：
            - 当前需要进一步明确的报修物品有：{category_to_ask}
            - 用户的最新话术：{history[-1:]}

            请执行以下任务：
            1. 如果有需要明确的报修物品类型（{category_to_ask}不为"无"），请引导用户选择具体的报修物品，例如：“您需要报修哪个{category_to_ask}呢？”
            2. 如果有需要明确的报修物品类型（{category_to_ask}不为"无"），请根据以下报修物品信息：
                {recommend_item_text}
                用markdown分点形式（“-”）告知用户每项报修物品的具体位置，如果报修物品信息为空则忽略。
                并请注意：
                如果用户提及“楼上”（代表23楼），“楼下”（代表22楼），或者是更明确的楼层信息，请按照用户提及的楼层信息酌情对报修物品信息进行过滤。
                例如：user提及“楼下冰箱坏了”，在报修物品信息中就只能有22楼的物品，不能出现23楼的物品。
            3. 如果用户既没有提供报修的物品，也没有明确类型，请询问用户：“您需要报修什么？”

            请将以上几点自然地组织成一段通顺的对话。
            """
            print(prompt)
            print(f"[{time.time() - start_time:.4f}s] 开始流式生成文本...")
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token

        except Exception as e:
            error_message = f"\n\n处理礼品澄清响应时发生异常:\n{traceback.format_exc()}"
            print(error_message)
            yield error_message

    def generate_repair_confirm_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        processed_slot_config = {k: {"数据类型": v["dtype"], "实体描述": v["name"]} for k, v in slot_config.items()}

        processed_slot_config.pop("is_valid", None)
        slot_for_show = copy.deepcopy(slot_info)
        slot_for_show.pop("is_valid", None)

        prompt = REPAIR_CONFIRM_INFO.replace("%slot_config%", str(processed_slot_config))
        prompt = prompt.replace("%slot_info%", str(slot_for_show))
        prompt = prompt.replace("%query%", str(history[-1:]))

        print(prompt)

        for token in self.llm_engine.get_llm_res(query=prompt):
            yield token

    def generate_repair_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        print("*** 开始报修响应 ***")
        start_time = time.time()

        try:
            api_res = repair(user_id=self.user_id, user_name=self.user_name, **slot_info)
            is_successful = api_res.get("code") == 0
        except Exception as e:
            api_res = {"code": 999, "msg": f"API请求异常: {e}"}
            is_successful = False

        processed_slot_config = {k: {"数据类型": v["dtype"], "实体描述": v["name"]} for k, v in slot_config.items()}
        processed_slot_config.pop("is_valid", None)
        slot_for_show = copy.deepcopy(slot_info)
        slot_for_show.pop("is_valid", None)

        if is_successful:
            # --- 成功路径 ---
            self.is_cleared = True
            self.repair_slot_cache = {k: None for k in slot_info.keys()}
            prompt = REPAIR_SUCCESS_INFO \
                .replace("%slot_config%", str(processed_slot_config)) \
                .replace("%slot_info%", str(slot_info))
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token
        else:
            # --- 失败路径 ---
            print(f"\n[{time.time() - start_time:.4f}s] 报修失败...")
            self.is_cleared = False

            try:
                # 步骤 2.2: 构建Prompt，让LLM只负责生成文本
                prompt = REPAIR_FAIL_INFO.replace("%query%", str(history[-1:]))
                prompt = prompt.replace("%user%", self.user_name)
                prompt = prompt.replace("%api_res%", str(api_res))
                prompt = prompt.replace("%slot_config%", str(processed_slot_config))
                prompt = prompt.replace("%slot_info%", str(slot_info))

                print(f"**回答生成**\n{prompt}")

                # 步骤 2.3: 流式生成文本部分
                print(f"\n[{time.time() - start_time:.4f}s] 开始流式生成失败响应文本...")
                for token in self.llm_engine.get_llm_res(query=prompt):
                    yield token

            except Exception as e:
                error_message = f"\n\n处理失败响应时发生异常:\n{traceback.format_exc()}"
                print(error_message)
                yield error_message

    def generate_card_info_gather_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        名片槽位信息收集（理论上这个场景不需要这一步，因为槽位一直都是全满的状态），但以防万一还是需要实现
        :param action_prompt:
        :param slot_config:
        :param slot_info:
        :param history:
        :return:

        """
        pass


    def generate_card_confirm_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        名片槽位信息修改确认，具体prompt参考其他场景的槽位信息修改确认实现方法
        :param action_prompt:
        :param slot_config:
        :param slot_info:
        :param history:
        :return:

        """
        processed_slot_config = {k: {"数据类型": v["dtype"], "实体描述": v["name"]} for k, v in slot_config.items()}
        processed_slot_config.pop("is_valid", None)

        # prefill_slot_info = get_user_info(self.user_id)
        # for k, v in prefill_slot_info.items():
        #     if not slot_info.get(k, ''):
        #         slot_info[k] = v

        slot_for_show = copy.deepcopy(slot_info)
        slot_for_show.pop("is_valid", None)

        prompt = NAMECARD_CONFIRM_INFO.replace("%slot_config%", str(processed_slot_config))
        prompt = prompt.replace("%slot_info%", str(slot_for_show))
        prompt = prompt.replace("%query%", str(history[-1:]))

        print(prompt)

        for token in self.llm_engine.get_llm_res(query=prompt):
            yield token


    def generate_card_generation_response(self, action_prompt, slot_config=None, slot_info=None, history=None):
        """
        名片生成任务提交，在这里调用名片生成函数，把回答文本和图片url分开流式输出（参考generate_info_gather_response）
        :param action_prompt:
        :param slot_config:
        :param slot_info:
        :param history:
        :return:

        """
        print("*** 开始响应名片生成 ***")
        start_time = time.time()

        try:
            # --- 步骤1: 并行获取所有依赖数据 ---
            namecard_front_url, namecard_back_url = get_namecard(slot_info=slot_info)

            # --- 步骤2: 构建Prompt并流式生成文本 ---
            self.is_successful_namecard = True
            self.namecard_slot_cache = {k: None for k in slot_info.keys()}
            prompt = NAMECARD_SUCCESS_INFO \
                .replace("%slot_config%", str(slot_config)) \
                .replace("%slot_info%", str(slot_info))
            for token in self.llm_engine.get_llm_res(query=prompt):
                yield token

            # --- 步骤3: 在文本流结束后，附加图片URL ---
            if namecard_front_url and isinstance(namecard_front_url, str) and namecard_front_url.startswith('http'):
                image_markdown = f"\n\n名片正面：\n![image]({namecard_front_url})"
                yield image_markdown
            else:
                yield f"\n\n名片正面图片加载失败: {namecard_front_url}" 

            if namecard_back_url and isinstance(namecard_back_url, str) and namecard_back_url.startswith('http'):
                image_markdown = f"\n\n名片背面：\n![image]({namecard_back_url})"
                yield image_markdown
            else:
                yield f"\n\n名片背面图片加载失败: {namecard_back_url}"

            print(f"\n*** 任务成功结束，总耗时: {time.time() - start_time:.4f}s ***")

        except Exception:
            try:
                self.is_successful_namecard = False
                prompt = NAMECARD_FAIL_INFO \
                    .replace("%slot_config%", str(slot_config)) \
                    .replace("%slot_info%", str(slot_info))

                for token in self.llm_engine.get_llm_res(query=prompt):
                    yield token

            except Exception as e:
                error_message = f"\n\n处理失败响应时发生异常:\n{traceback.format_exc()}"
                print(error_message)
                yield error_message

            yield error_message