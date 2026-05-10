# 导入类型注解：用于指定函数参数类型（如列表）
from typing import List

# 导入 LangChain 工具装饰器：把普通函数变成 AI 可调用的工具
from langchain_core.tools import tool

# 导入项目日志工具：打印日志
from app.core.logger_handler import logger

# 导入 RAG 核心服务：检索知识库文档
from app.rag.rag_service import RagService
# 导入文档重排序服务：优化检索结果顺序
from app.rag.reorder_service import reorder_service

# 导入 JWT 工具：解析用户登录令牌
from app.utils.auth_utils import decode_django_jwt

# 导入时间模块
import datetime


# ==========================
# 工具1：RAG 知识库检索 + 生成摘要
# ==========================
@tool(
    description="用于从向量数据库里检索文档并生成摘要，返回包含文档列表和摘要的结果。"
                "返回格式为：'摘要: [摘要内容]\n\n检索到的文档列表:\n1. [文档1内容]\n2. [文档2内容]\n...'。"
                "注意：文档已经过自动重排序，无需再调用重排序工具"
)
async def rag_summary_tools(query: str) -> str:
    """
    AI 工具：RAG 知识库检索工具
    功能：根据用户问题，从知识库检索相关文档，并生成摘要
    参数：query - 用户的问题/查询语句
    返回：格式化后的摘要 + 文档列表
    """
    # 调用 RAG 服务，执行检索并获取结果（文档 + 摘要）
    result = await RagService().get_documents_and_summary(query)
    # 从返回结果中提取文档列表
    documents = result.get("documents", [])
    # 从返回结果中提取摘要
    summary = result.get("summary", "")

    # 按指定格式拼接最终返回给 AI 的内容
    formatted_result = f"摘要: {summary}\n\n"
    formatted_result += "检索到的文档列表（已重排序）:\n"
    # 遍历文档，编号展示
    for i, doc in enumerate(documents, 1):
        formatted_result += f"{i}. {doc}\n"

    # 返回格式化后的字符串给大模型
    return formatted_result


# ==========================
# 工具2：文档重排序（优化相关性顺序）
# ==========================
@tool(
    description="用于对文档列表进行重排序，传入查询语句query和文档列表documents，返回重排序后的文档列表，包含文档内容和相似度。"
                "注意：rag_summary_tools已内置重排序功能，通常不需要单独调用此工具"
)
async def reorder_documents_tools(query: str, documents: List[str]) -> str:
    """
    AI 工具：文档重排序工具
    功能：对已有文档列表按与问题的相关性重新排序
    参数：query - 查询问题；documents - 待排序的文档列表
    返回：排序后的结果
    """
    # 调用重排序服务
    result = await reorder_service.reorder_documents(query, documents)
    # 如果调用成功
    if result["success"]:
        # 格式化结果
        formatted_result = await reorder_service.format_reorder_result(result["documents"])
        # 打印日志
        logger.info(formatted_result)
        return formatted_result
    else:
        # 失败返回错误信息
        return f"重排序失败: {result['error']}"


# ==========================
# 工具3：从 JWT 令牌获取当前登录用户信息
# ==========================
@tool(
    description="当用户明确问自己的ID和用户名时，从JWT中获取当前用户ID和用户名，参数为完整的JWT token字符串"
)
async def get_user_info_tools(token: str) -> str:
    """
    AI 工具：获取当前登录用户信息
    功能：解析 JWT token，获取用户ID、用户名
    参数：token - 用户登录凭证
    返回：用户信息
    """
    # 调用工具解析 token
    payload = decode_django_jwt(token)
    if payload:
        # 提取用户信息
        user_id = payload.get("user_id", "未知")
        user_name = payload.get("user_name", "未知")
        return f"用户信息：\n- 用户ID: {user_id}\n- 用户名: {user_name}"
    else:
        return "无法解析JWT token，无法获取用户信息"


# ==========================
# 工具4：获取指定城市天气（示例工具）
# ==========================
@tool(
    description="用于获取天气信息，需要提供城市名称作为参数，你需要从用户输入中提取城市名称，是str类型"
)
async def get_weather_tools(city: str = None) -> str:
    """
    AI 工具：获取天气
    功能：返回指定城市的天气（模拟）
    参数：city - 城市名
    """
    if not city:
        return "请提供城市名称"
    # 模拟返回（真实项目可对接天气 API）
    return f"【{city}】的天气是晴朗的"


# ==========================
# 工具5：获取当前系统时间
# ==========================
@tool(
    description="用于获取当前年月日时分的工具"
)
async def what_time_is_now() -> str:
    """
    AI 工具：获取当前时间
    功能：返回当前年月日时分
    """
    return f"当前时间是：{datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}"