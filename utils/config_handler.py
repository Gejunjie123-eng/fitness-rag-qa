import yaml
from dotenv import load_dotenv

from utils.path_tools import get_abs_path


# 启动时从项目根目录 .env 读取环境变量，避免依赖终端手动设置
# 默认 override=False：已存在的环境变量不会被 .env 覆盖（与原 setdefault 语义一致）
load_dotenv(get_abs_path(".env"))


class ConfigHandler(object):
    @staticmethod
    def load_yaml(config_path: str, encoding: str = "utf-8"):
        with open(config_path, "r", encoding=encoding) as f:
            return yaml.load(f.read(), Loader=yaml.FullLoader)

    @staticmethod
    def load_rag_config(config_path: str = get_abs_path("config/rag.yml"), encoding="utf-8"):
        with open(config_path, "r", encoding=encoding) as f:
            return yaml.load(f.read(), Loader=yaml.FullLoader)

    @staticmethod
    def load_prompts_config(config_path: str = get_abs_path("config/prompts.yml"), encoding="utf-8"):
        with open(config_path, "r", encoding=encoding) as f:
            return yaml.load(f.read(), Loader=yaml.FullLoader)

    @staticmethod
    def load_chroma_config(config_path: str = get_abs_path("config/chroma.yml"), encoding="utf-8"):
        with open(config_path, "r", encoding=encoding) as f:
            return yaml.load(f.read(), Loader=yaml.FullLoader)

    @staticmethod
    def load_agent_config(config_path: str = get_abs_path("config/agent.yml"), encoding="utf-8"):
        with open(config_path, "r", encoding=encoding) as f:
            return yaml.load(f.read(), Loader=yaml.FullLoader)


rag_conf = ConfigHandler.load_rag_config()
prompts_conf = ConfigHandler.load_prompts_config()
chroma_conf = ConfigHandler.load_chroma_config()
agent_conf = ConfigHandler.load_agent_config()