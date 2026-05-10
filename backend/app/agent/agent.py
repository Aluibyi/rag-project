import os
import json
import asyncio
from langsmith import traceable
from typing import List, Optional, AsyncGenerator

from langchain_classic.agents import AgentExecutor, create_tool_calling_agent
from langchain_community.chat_models import ChatTongyi
from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import BaseTool

from app.agent.agent_middleware import get_middleware
from app.agent.agent_tools import rag_summary_tools, get_weather_tools, what_time_is_now, get_user_info_tools, \
    reorder_documents_tools
from app.core.logger_handler import logger
from app.services import session_manager as sm
from app.utils.prompt_loader import load_prompt


class AgentFactory:
    """
    【核心类】Agent 工厂
    作用：每次对话都创建全新的 Agent，避免会话污染、支持动态配置
    功能：
        1. 统一管理模型、工具、提示词
        2. 每次请求生成独立的 Agent 实例
        3. 支持自定义工具/模型/提示词
    """

    def __init__(
            self,
            model: str = "qwen3-max",
            api_key: Optional[str] = None,
            default_tools: Optional[List[BaseTool]] = None,
            default_middleware: Optional[List] = None,
            default_system_prompt: Optional[str] = None,
    ):
        """
        工厂初始化（只存配置，不创建实例）
        """
        # 大模型名称
        self.model = model
        # API Key（不传则从环境变量读取）
        self.api_key = api_key or os.getenv("CHAT_API_KEY")
        # 默认工具列表
        self.default_tools = default_tools or self._get_default_tools()
        # 默认中间件（日志/监控）
        self.default_middleware = default_middleware or self._get_default_middleware()
        # 默认系统提示词
        self.default_system_prompt = default_system_prompt or self._get_default_system_prompt()

    @staticmethod
    def _get_default_tools() -> List[BaseTool]:
        """
        【内部】注册所有 AI 可用工具
        这里把之前写的 tools 全部注册进来
        """
        return [
            rag_summary_tools,       # RAG知识库检索
            get_weather_tools,       # 天气查询
            what_time_is_now,        # 当前时间
            get_user_info_tools,     # 获取用户信息
            reorder_documents_tools, # 文档重排序
        ]

    def _get_default_middleware(self) -> List:
        """
        【内部】获取中间件（日志、监控、钩子）
        """
        return get_middleware()

    @staticmethod
    def _get_default_system_prompt() -> str:
        """
        【内部】加载系统提示词（从文件读取）
        """
        return load_prompt('main_prompt')

    def _create_chat_model(self, custom_model: Optional[str] = None):
        """
        【内部】创建通义千问模型实例
        """
        api_key = os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        base_url = os.getenv("ALIYUN_BASE_URL")
        
        return ChatTongyi(
            model=custom_model or self.model,
            api_key=api_key,
            streaming=True,  # 开启流式输出
            top_p=0.7,
        )

    def _create_prompt(self, custom_system_prompt: Optional[str] = None) -> ChatPromptTemplate:
        """
        【内部】构建提示词模板
        包含：系统提示词 + 历史消息 + 用户输入
        """
        return ChatPromptTemplate.from_messages([
            ("system", "{system_prompt}"),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad")
        ])

    def create_agent_executor(
            self,
            custom_tools: Optional[List[BaseTool]] = None,
            custom_model: Optional[str] = None,
            custom_system_prompt: Optional[str] = None,
            verbose: bool = True,
            return_intermediate_steps: bool = True,
            **kwargs
    ) -> AgentExecutor:
        """
        【核心方法】创建全新的 AgentExecutor
        每次对话都会调用一次，确保会话隔离
        """
        # 1. 创建模型、提示词、工具
        chat_model = self._create_chat_model(custom_model)
        prompt = self._create_prompt()
        tools = custom_tools or self.default_tools
        system_prompt = custom_system_prompt or self.default_system_prompt

        # 2. 创建工具调用 Agent
        agent = create_tool_calling_agent(chat_model, tools, prompt)

        # 3. 返回可执行的 Agent（带工具、带记忆）
        return AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=verbose,
            return_intermediate_steps=return_intermediate_steps,
            **kwargs
        )


# ==========================
# 全局单例工厂（整个项目共用）
# ==========================
agent_factory = AgentFactory()


def get_agent_executor():
    """
    给外部提供 Agent 实例
    """
    return agent_factory.create_agent_executor()


# ==========================
# 普通对话接口（非流式）
# ==========================
async def get_agent_response(
        query: str,
        history: Optional[List[tuple]] = None,
        custom_tools: Optional[List[BaseTool]] = None,
        **kwargs
):
    """
    普通非流式对话接口
    输入问题 → 执行 Agent → 返回完整答案
    """
    try:
        # 1. 获取全新 Agent
        agent_executor = agent_factory.create_agent_executor(custom_tools=custom_tools,** kwargs)

        # 2. 构建聊天历史
        chat_history: List[BaseMessage] = []
        if history:
            from langchain_core.messages import HumanMessage, AIMessage
            for user_msg, assistant_msg in history:
                chat_history.append(HumanMessage(content=user_msg))
                chat_history.append(AIMessage(content=assistant_msg))

        # 3. 执行并流式接收结果
        full_response = []
        steps = []
        async for chunk in agent_executor.astream({
            "input": query,
            "chat_history": chat_history,
            "system_prompt": agent_factory.default_system_prompt
        }):
            if "output" in chunk:
                full_response.append(chunk["output"])
            elif "intermediate_steps" in chunk:
                for action, observation in chunk["intermediate_steps"]:
                    logger.info(f"\n\n🧠 [Agent 思考] {action.log}")
                    logger.info(f"🛠️ [调用工具] {action.tool}")
                    logger.info(f"📥 [工具输入] {action.tool_input}")
                    logger.info(f"📤 [工具结果] {observation}\n")
                    steps.append({
                        "thought": action.log,
                        "tool": action.tool,
                        "tool_input": action.tool_input,
                        "tool_output": observation
                    })

        return {
            "response": "".join(full_response) if full_response else "抱歉，我无法理解您的请求。",
            "steps": steps
        }

    except Exception as e:
        logger.error(f"Agent 执行错误: {str(e)}", exc_info=True)
        return {
            "response": f"抱歉，处理您的请求时出现了错误: {str(e)}",
            "steps": []
        }


# ==========================
# 【最重要】流式对话接口（前端实时显示）
# ==========================
@traceable
async def get_agent_stream_response(
        query: str,
        session_id: str,
        user_id: str,
        custom_tools: Optional[List[BaseTool]] = None,
        **kwargs
) -> AsyncGenerator[str, None]:
    """
    流式响应接口（前端逐字输出）
    功能：
        1. 读取会话历史
        2. 创建 Agent
        3. 执行思考 + 工具调用
        4. 逐字返回结果
        5. 保存对话历史
    """
    try:
        logger.info(f"【Agent流式响应】开始处理请求，用户ID: {user_id}, 会话ID: {session_id}, 查询: {query}")

        # 1. 获取历史聊天记录
        history = await sm.session_manager.get_history(session_id, user_id)
        logger.info(f"【Agent流式响应】获取会话历史成功，历史记录数: {len(history)}")

        # 2. 构建聊天历史格式
        chat_history: List[BaseMessage] = []
        if history:
            from langchain_core.messages import HumanMessage, AIMessage
            for user_msg, assistant_msg in history:
                chat_history.append(HumanMessage(content=user_msg))
                chat_history.append(AIMessage(content=assistant_msg))

        # 3. 创建独立的 Agent
        agent_executor = agent_factory.create_agent_executor(custom_tools=custom_tools,** kwargs)

        full_response = []
        steps = []

        # 4. 发送开始标记
        yield f"data: {json.dumps({'type': 'response', 'content': '', 'session_id': session_id}, ensure_ascii=False)}\n\n"

        # 5. 执行 Agent 并流式接收内容
        async for chunk in agent_executor.astream({
            "input": query,
            "chat_history": chat_history,
            "system_prompt": agent_factory.default_system_prompt
        }):
            # 如果是模型输出
            if "output" in chunk:
                chunk_content = chunk["output"]
                full_response.append(chunk_content)
                
                # 逐字推送给前端
                for char in chunk_content:
                    yield f"data: {json.dumps({'type': 'response', 'content': char}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.02)  # 控制流速

            # 如果是工具调用步骤
            elif "intermediate_steps" in chunk:
                for action, observation in chunk["intermediate_steps"]:
                    logger.info(f"\n\n🧠 [Agent 思考] {action.log}")
                    logger.info(f"🛠️ [调用工具] {action.tool}")
                    logger.info(f"📥 [工具输入] {action.tool_input}")
                    logger.info(f"📤 [工具结果] {observation}\n")
                    steps.append({
                        "thought": action.log,
                        "tool": action.tool,
                        "tool_input": action.tool_input,
                        "tool_output": observation
                    })

        # 6. 最终回复
        response = "".join(full_response) if full_response else "抱歉，我无法理解您的请求。"

        # 7. 保存对话到会话
        await sm.session_manager.add_message(session_id, user_id, query, response)
        logger.info(f"【Agent流式响应】添加到会话历史成功")

        # 8. 发送结束标记
        yield f"data: {json.dumps({'type': 'done', 'session_id': session_id}, ensure_ascii=False)}\n\n"
        logger.info(f"【Agent流式响应】处理完成，会话ID: {session_id}")

    except Exception as e:
        logger.error(f"【Agent流式响应】处理请求失败: {e}", exc_info=True)
        error_message = f"错误: {str(e)}"
        yield f"data: {json.dumps({'type': 'error', 'content': error_message, 'session_id': session_id}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"