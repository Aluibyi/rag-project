# 导入依赖：Agent状态、中间件装饰器、LangGraph运行时
from langchain.agents import AgentState
from langchain.agents.middleware import wrap_tool_call, wrap_model_call, after_model, before_model, after_agent, \
    before_agent
from langgraph.runtime import Runtime

# 导入项目自己的日志工具（用来输出漂亮日志）
from app.core.logger_handler import logger

# ==========================
# 1. Agent 生命周期钩子
# ==========================

@before_agent
def log_before_agent(status: AgentState, runtime: Runtime):
    """
    【Agent 运行前】
    作用：智能体（Agent）开始思考/执行之前，打印日志
    """
    logger.info(f"[before_agent] agent启动， 输入：{status['messages']}， 共{len(status['messages'])}条消息")


@after_agent
def log_after_agent(status: AgentState, runtime: Runtime):
    """
    【Agent 运行后】
    作用：Agent 执行完一轮思考/工具调用后打印日志
    """
    logger.info(f"[after_agent] agent运行结束， 输出：{status['messages']}， 共{len(status['messages'])}条消息")


# ==========================
# 2. 大模型（Model）生命周期钩子
# ==========================

@before_model
def log_before_model(status: AgentState, runtime: Runtime):
    """
    【大模型调用前】
    作用：LLM（如通义千问）真正发起请求前打印输入
    """
    logger.info(f"[before_model] model启动， 输入：{status['messages']}， 共{len(status['messages'])}条消息")


@after_model
def log_after_model(status: AgentState, runtime: Runtime):
    """
    【大模型调用后】
    作用：大模型返回结果后打印输出
    """
    logger.info(f"[after_model] model运行结束， 输出：{status['messages']}， 共{len(status['messages'])}条消息")


# ==========================
# 3. 调用包装钩子（更底层）
# ==========================

@wrap_model_call
def model_call_hook(request, handler):
    """
    【包装模型调用】
    作用：在模型被调用时触发，可修改请求、记录耗时、加监控
    """
    logger.info("模型调用了")
    return handler(request)  # 执行真正的模型调用


@wrap_tool_call
def tool_call_hook(request, handler):
    """
    【包装工具调用】
    作用：Agent 决定调用工具（如搜索、查询数据库）时触发
    可记录：调用了哪个工具、传入什么参数
    """
    logger.info(f"工具{request.tool_call['name']}调用了, 传入参数{request.tool_call['args']}")
    return handler(request)  # 执行真正的工具调用


# ==========================
# 4. 导出所有中间件（给主程序注册用）
# ==========================
def get_middleware():
    """
    【核心导出函数】
    把所有中间件打包成列表，让 LangGraph 可以统一注册
    """
    return [
        log_before_agent,   # Agent 前
        log_after_agent,    # Agent 后
        log_before_model,   # 模型前
        log_after_model,    # 模型后
        model_call_hook,    # 模型调用包装
        tool_call_hook,     # 工具调用包装
    ]