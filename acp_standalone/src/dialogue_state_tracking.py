# coding:utf-8

class DST:
    def __init__(self, session_id, scene, start_node, empty_slot_info, system_info, action_info, history=None):
        self.session_id = session_id
        self.scene = scene
        self.cur_node = start_node
        self.slot_info = empty_slot_info
        self.system_info = system_info
        self.action_info = action_info
        self.history = history if history is not None else []
        # 下列参数主要服务于多场景跳转情景
        self.scene_track = []  # 记录过往场景信息，主要用于多场景跳转时的记录与回溯
        self.last_node_before_reply = ""
        self.all_slot_info = {}
        self.all_system_info = {}

    def update(self, node_info, child_info, intent, ner_info, all_scene_info):
        """
        根据节点信息以及intent+ner信息，更新DST
        :param node_info: 当前节点信息
        :param child_info: 所有候选子节点信息
        :param intent: 当前识别到的意图
        :param ner_info: 当前维护的槽位信息
        :param all_scene_info: 所有场景信息
        :return:
        """
        cur_node_type = node_info["node_type"]
        # 根据不同的节点类型调用不同的处理函数，返回更新后的节点
        next_node = eval(f"self.{cur_node_type}_func")(node_info, child_info, intent, ner_info, all_scene_info)
        # 更新槽位信息，初步逻辑是直接覆盖，实体识别函数会维护当前槽位信息
        self.cur_node = next_node
        # 如果切换了场景，这里不能直接覆盖
        if ner_info != "FAIL":
            for key in self.slot_info.keys():
                if key in ner_info:
                    self.slot_info[key] = ner_info[key]
        print("*****dst info start*****")
        print("current scene: ", self.scene)
        print("current node: ", self.cur_node)
        print("current slot_info: ", self.slot_info)
        print("current system_info: ", self.system_info)
        print("current scene_track: ", self.scene_track)
        print("current last_node_before_reply: ", self.last_node_before_reply)
        print("current all_slot_info: ", self.all_slot_info)
        print("current all_system_info: ", self.all_system_info)
        print("*****dst info end*****")

    # 下方定义的函数，分别对应不同节点类型的跳转处理，注意函数名称需要和节点类型相对于，例如“intent”节点对应intent_func()
    def intent_func(self, node_info, child_info, intent, ner_info, all_scene_info):
        """
        意图识别节点，根据意图决定next node，意图包含chitchat和其他
        """
        intent_2_node = {}
        for flow in child_info:
            intent_2_node[flow["flow_info"]] = flow["end_node"]
        if intent in intent_2_node:
            return intent_2_node[intent]
        else:
            return self.cur_node

    def form_func(self, node_info, child_info, intent, ner_info, all_scene_info):
        """
        根据槽位完成情况进行相对应的跳转，如都不满足则停留在原节点
        """
        for flow in child_info:
            flow_info = flow["flow_info"]
            if flow_info == "ner_full":  # 当ner填满时
                full_flag = True
                scene_title = all_scene_info.all_scene[self.scene]["scene_title"]
                slot_needed = node_info["slot_needed"]
                if scene_title == "华院礼品领取":
                    slot_needed = [
                        x for x in slot_needed
                        if x not in ["price_max", "price_min", "stock_min", "record_start_date"]
                    ]
                for slot_key in slot_needed:
                    slot_value = ner_info[slot_key]
                    if not slot_value or len(slot_value) == 0:
                        full_flag = False
                        break
                if full_flag:
                    return flow["end_node"]
        # 当没有走到上述任何一个子节点时，停留在当前节点
        return self.cur_node

    def system_func(self, node_info, child_info, intent, ner_info, all_scene_info):
        """
        根据system flow中的判断，决定节点的跳转
        """
        for flow in child_info:
            flow_info = flow["flow_info"]
            # 对判断条件中的实体信息进行替换
            for k, v in self.system_info.items():
                if f"%{k}%" in flow_info:
                    if type(v) == str:
                        v = f"'{v}'"
                    else:
                        v = f"{v}"
                    flow_info = flow_info.replace(f"%{k}%", v)
            for k, v in self.slot_info.items():
                if f"%{k}%" in flow_info:
                    if type(v) == str:
                        v = f"'{v}'"
                    else:
                        v = f"{v}"
                    flow_info = flow_info.replace(f"%{k}%", v)
            flag = eval(flow_info)
            if flag:
                return flow["end_node"]

        # 场景设定时应当确保任何情况下都可以进入到某个子节点，这里用当前节点兜底，正常情况下不会触发
        return self.cur_node

    def scene_func(self, node_info, child_info, intent, ner_info, all_scene_info):
        """
        场景切换节点，该节点表示需要对于当前任务场景进行切换
        """
        # 先记录当前场景的信息以便之后回溯
        self.scene_track.append([self.scene, self.last_node_before_reply])
        self.all_slot_info.update(self.slot_info)
        self.all_system_info.update(self.system_info)
        # 再更新dst各部分信息
        self.scene = node_info["scene_entered"]
        scene_info = all_scene_info.all_scene[self.scene]
        self.cur_node = scene_info["start_node"]
        # 对于slot_info和system_info，如果之前的对话中已经有所记录，则直接赋值，反之为None
        self.slot_info = {}
        for key in scene_info["slot_info"].keys():
            if key in self.all_slot_info:
                self.slot_info[key] = self.all_slot_info[key]
            else:
                self.slot_info[key] = None
        self.system_info = scene_info["system_info"]
        for key in self.system_info.keys():
            if key in self.all_system_info:
                self.system_info[key] = self.all_system_info[key]
        self.action_info = {}
        for each_node, node_info in scene_info["node"].items():
            if node_info["node_action"]:
                self.action_info[each_node] = node_info["node_action"]
        return self.cur_node

    def end_func(self, node_info, child_info, intent, ner_info, all_scene_info):
        """
        场景结束节点，进入到该位置表示子场景已结束，需回溯到之前场景
        """
        # 先记录当前场景的信息
        self.all_slot_info.update(self.slot_info)
        self.all_system_info.update(self.system_info)
        # 回溯到之前的场景
        self.scene = self.scene_track[-1][0]
        self.cur_node = self.scene_track[-1][1]
        del(self.scene_track[-1])
        scene_info = all_scene_info.all_scene[self.scene]
        # 对于slot_info和system_info，如果之前的对话中已经有所记录，则直接赋值，反之为None
        self.slot_info = {}
        for key in scene_info["slot_info"].keys():
            if key in self.all_slot_info:
                self.slot_info[key] = self.all_slot_info[key]
            else:
                self.slot_info[key] = None
        self.system_info = scene_info["system_info"]
        for key in self.system_info.keys():
            if key in self.all_system_info:
                self.system_info[key] = self.all_system_info[key]
        self.action_info = {}
        for each_node, node_info in scene_info["node"].items():
            if node_info["node_action"]:
                self.action_info[each_node] = node_info["node_action"]
        return self.cur_node

    def to_dict(self):
        """
        将当前DST对象序列化为字典
        :return: dict
        """
        return {
            "session_id": self.session_id,
            "scene": self.scene,
            "cur_node": self.cur_node,
            "slot_info": self.slot_info,
            "system_info": self.system_info,
            "action_info": self.action_info,
            "history": self.history,
            "scene_track": self.scene_track,
            "last_node_before_reply": self.last_node_before_reply,
            "all_slot_info": self.all_slot_info,
            "all_system_info": self.all_system_info,
        }

    @staticmethod
    def from_dict(data):
        """
        根据字典反序列化为DST对象
        :param data: dict
        :return: DST
        """
        dst = DST(
            session_id=data["session_id"],
            scene=data["scene"],
            start_node=data["cur_node"],
            empty_slot_info=data["slot_info"],
            system_info=data["system_info"],
            action_info=data["action_info"]
        )
        dst.history = data.get("history", [])
        dst.scene_track = data.get("scene_track", [])
        dst.last_node_before_reply = data.get("last_node_before_reply", "")
        dst.all_slot_info = data.get("all_slot_info", {})
        dst.all_system_info = data.get("all_system_info", {})
        return dst
