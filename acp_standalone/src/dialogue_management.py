# coding:utf-8
import time
import redis
import json
import copy
from threading import Thread
from src.cache import DSTCache
from src.scene_info import Scene
from src.parser import QueryParser
from src.actions import ActionFunc
import traceback

from src.gift import get_all_gifts
from configs import REDIS_CONFIG

class DM:
    def __init__(self):
        self.dst_cache = DSTCache()
        self.all_scene_info = Scene()
        self.action = ActionFunc()
        # self.parser_cache = {}
        self.redis_client = redis.StrictRedis(decode_responses=True, **REDIS_CONFIG)

        self._pre_cache_gift_images()

    def _pre_cache_gift_images(self):
        """
        在一个后台线程中预先下载并缓存所有礼品图片，避免阻塞服务启动。
        """
        def cache_task():
            print("--- [后台任务] 开始预缓存礼品图片... ---")
            start_time = time.time()
            try:
                # 调用 get_all_gifts 函数，内部已经包含了缓存逻辑。
                get_all_gifts()
                end_time = time.time()
                print(f"--- [后台任务] 礼品图片预缓存完成，耗时: {end_time - start_time:.4f}s ---")
            except Exception as e:
                print(f"--- [后台任务] 礼品图片预缓存失败: {e} ---")

        # 守护线程会随着主程序的退出而退出，不会阻塞服务关闭
        thread = Thread(target=cache_task, daemon=True)
        thread.start()

    def mark_session_started(self, session_id):
        self.redis_client.setex(f"session:{session_id}:started", 3600, "1")

    def unmark_session_started(self, session_id):
        self.redis_client.delete(f"session:{session_id}:started")

    def has_session(self, session_id: str) -> bool:
        return self.redis_client.exists(f"session:{session_id}:started")

    def _get_parser(self, session_id):
        """
        根据session_id获取QueryParser实例
        :param session_id:
        :return: QueryParser实例或None
        """
        parser_data = self.redis_client.get(f"{session_id}_parser")
        if parser_data is not None:
            return QueryParser.from_dict(json.loads(parser_data))
        else:
            return None

    def _set_parser(self, session_id, parser):
        """
        设置或更新parser到cache中
        :param session_id:
        :param parser: QueryParser实例
        :return:
        """
        self.redis_client.set(f"{session_id}_parser", json.dumps(parser.to_dict()))

    def _remove_parser(self, session_id):
        """
        删除某个session_id对应的parser
        :param session_id:
        :return:
        """
        self.redis_client.delete(f"{session_id}_parser")

    def start(self, session_id, scene_name, user_id="", user_name=""):
        """
        对话启动，创建新的dst，并返回response
        :param session_id: 唯一id
        :param scene_name: 场景名称，对应scene中json里的场景字段
        :param user_id:
        :param user_name:
        :return: flag(是否成功) + flag(是否流程结束)  + 流式返回response文本信息
        """
        try:
            print("!!!!new dm.start")
            scene_info = self.all_scene_info.get_scene_info(scene_name)
            dst = self.dst_cache.create_dst(session_id, scene_info)
            dst = self.action.execute(dst)
            parser = QueryParser(user_id=user_id, user_name=user_name)
            self._set_parser(f"{session_id}", parser)
            self.mark_session_started(session_id)
            return True, False, self._get_response(session_id, dst)
        except:
            return False, False, self._get_error_response(traceback_info=traceback.format_exc())

    def reply(self, session_id, query, scene_name=None, user_id=None, user_name=None, initial_history=None):
        """
        对话流程中，根据用户话术，更新dst，并返回response
        :param session_id: 唯一id
        :param query: 用户当前话术
        :param scene_name:
        :param user_id:
        :param user_name:
        :param initial_history:
        :return: flag(是否成功) + flag(是否流程结束) + 流式返回response文本信息
        """
        try:
            # 尝试获取现有的 DST 和 Parser
            dst = self.dst_cache.get_dst(session_id)
            parser = self._get_parser(session_id)

            # 如果 DST 不存在，说明是新会话，执行初始化
            if dst is None:
                print(f"!!!! Lazy Start: Initializing session {session_id} within reply().")
                if not scene_name:
                    raise ValueError("scene_name is required to start a new session.")

                # 1. 执行原 start 方法中的设置逻辑
                scene_info = self.all_scene_info.get_scene_info(scene_name)
                dst = self.dst_cache.create_dst(session_id, scene_info, history=initial_history)
                parser = QueryParser(user_id=user_id, user_name=user_name)

                # 2. 【关键】执行场景特定的同步初始化
                # 对于礼品场景，我们需要加载礼品数据
                if scene_name == "unidt_gift_pickup":
                    parser.init_gift_data()  # 调用我们下一步将创建的同步方法

                self._set_parser(session_id, parser)
                self.mark_session_started(session_id)
                # 初始化完成，此时不产生任何“欢迎”回复，直接进入后续流程
            # # 获取当前对话状态
            # dst = self.dst_cache.get_dst(session_id)
            dst.last_node_before_reply = dst.cur_node
            dst.history.append({"user": query})
            print(f"&&&&&&&&&&当前处于节点：{dst.cur_node}&&&&&&&&&")
            # 识别用户话术意图和实体
            intent, ner_info = self._get_intent_ner(dst, query, session_id)
            # 更新对话状态，并执行更新后的节点所配置的action
            node_info = self.all_scene_info.get_node_info(dst.scene, dst.cur_node)
            child_info = self.all_scene_info.get_child_node(dst.scene, dst.cur_node)
            dst.update(node_info, child_info, intent, ner_info, self.all_scene_info)
            dst = self.action.execute(dst)
            # 如果当前节点类型为system类型节点，则继续进行逻辑跳转，直到遇到非system节点(即用户交互节点)
            while True:
                node_info = self.all_scene_info.get_node_info(dst.scene, dst.cur_node)
                child_info = self.all_scene_info.get_child_node(dst.scene, dst.cur_node)
                # 如果当前处于form节点，判断一次当前信息是否已经符合该节点跳转的条件，例如如果槽位已经填满了，则直接跳转下一节点
                if node_info["node_type"] == "form":
                    dst.update(node_info, child_info, intent, ner_info, self.all_scene_info)
                    dst = self.action.execute(dst)
                    node_info = self.all_scene_info.get_node_info(dst.scene, dst.cur_node)
                    child_info = self.all_scene_info.get_child_node(dst.scene, dst.cur_node)
                if node_info["node_type"] not in ["system", "scene"]:
                    break
                dst.update(node_info, child_info, intent, ner_info, self.all_scene_info)
                dst = self.action.execute(dst)
            # 保存对话状态
            self.dst_cache.set_dst(session_id, dst)
            end_flag = self.all_scene_info.get_node_info(dst.scene, dst.cur_node)["node_type"] == "end" and len(dst.scene_track) == 0
            # 返回response信息
            return True, end_flag, self._get_response(session_id, dst)
        except:
            return False, False, self._get_error_response(traceback_info=traceback.format_exc())

    def end(self, session_id):
        """
        结束某个对话状态
        :param session_id: 唯一id
        :return:
        """
        self.dst_cache.remove_dst(session_id)
        self._remove_parser(session_id)
        self.unmark_session_started(session_id)

    def get_info(self, session_id):
        """
        返回某组对话所收集到的信息
        :param session_id:
        :return:
        """
        try:
            dst = self.dst_cache.get_dst(session_id)
            all_info = copy.deepcopy(dst.all_system_info)
            all_info.update(dst.all_slot_info)
            all_info.update(dst.system_info)
            all_info.update(dst.slot_info)
            return all_info
        except:
            return {}


    def _get_intent_ner(self, dst, query, session_id):
        """
        根据当前用户query以及节点信息，返回对应的意图和实体
        :return: intent + ner
        """
        scene_title = self.all_scene_info.all_scene[dst.scene]["scene_title"]
        child_info = self.all_scene_info.get_child_node(dst.scene, dst.cur_node)
        child_intent = [item["flow_info"] for item in child_info if item["flow_type"] == "intent"]
        all_intent = child_intent + self.all_scene_info.all_scene[dst.scene]["global_intent"]
        all_intent_info = self.all_scene_info.all_scene[dst.scene]["intent_info"]
        intent_config = {k:v for k,v in all_intent_info.items() if k in all_intent}

        slot_config = self.all_scene_info.all_scene[dst.scene]["slot_info"]
        slot_info = dst.slot_info
        history = dst.history
        parser = self._get_parser(session_id)
        info = parser.parse(history, query, scene_title, intent_config, slot_config, slot_info)
        self._set_parser(session_id, parser)
        return info["intent"], info["entities"]

    def _get_response(self, session_id, dst):
        """
        根据当前dst信息，返回机器人response话术
        :return: 流式返回response文本信息
        """
        scene_title = self.all_scene_info.all_scene[dst.scene]["scene_title"]
        node_info = self.all_scene_info.get_node_info(dst.scene, dst.cur_node)
        node_prompt = node_info["node_prompt"]
        # 对于槽位相关信息，如果当前节点有slot_needed，则仅传参部分slot信息
        slot_config = self.all_scene_info.all_scene[dst.scene]["slot_info"]
        slot_info = dst.slot_info
        if "slot_needed" in node_info:
            slot_needed = node_info["slot_needed"]
            if scene_title == "华院礼品领取":
                slot_needed += ["price_max", "price_min", "stock_min", "record_start_date"]
            if scene_title in ["华院餐室预定助手", "华院报修助手"]:
                slot_needed += ["remark"]
            slot_config = {k: v for k, v in slot_config.items() if k in slot_needed}
            slot_info = {k: v for k, v in slot_info.items() if k in slot_needed}
        history = dst.history
        whole_response = ""
        # Response-based actions
        action_flag = False
        node_action = dst.action_info.get(dst.cur_node, None)
        print("cur node actions: ", node_action)
        if node_action:
            for action in node_action:
                if action["execute_times"] is False:
                    action_flag = True
                    parser = self._get_parser(session_id)
                    for token in eval(f"parser.{action['action_name']}")(
                            action["action_prompt"],
                            slot_config,
                            slot_info,
                            history
                    ):
                        whole_response += token
                        yield token
                    self._set_parser(session_id, parser)
                    dst.system_info["is_valid"] = self._get_parser(session_id).is_valid
        if not action_flag:
            parser = self._get_parser(session_id)
            for token in parser.generate_response(history, scene_title, node_prompt, slot_config, slot_info):
                whole_response += token
                yield token
            self._set_parser(session_id, parser)
        dst.history.append({"bot": whole_response})
        self.dst_cache.set_dst(session_id, dst)


    def _get_error_response(self, traceback_info):
        """
        调用出错时，返回错误信息
        :return:
        """
        yield traceback_info


if __name__ == "__main__":
    pass

