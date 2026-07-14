import os

# Relate every file path to this dir
ROOT_PATH = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
CONFIG_PATH = f"{ROOT_PATH}/configs/"

SRC_PATH = f"{ROOT_PATH}/src/"
SCENE_PATH = f"{ROOT_PATH}/scene/"
TESTS_DATA_PATH = f"{ROOT_PATH}/tests/data/"
TMP_PATH = f"{ROOT_PATH}/tmp/"
CSS_PATH = f"{ROOT_PATH}/css/"

IMG_PATH = f"{ROOT_PATH}/img/"
FONT_PATH = f"{ROOT_PATH}/font/"