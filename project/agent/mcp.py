"""
实现 LangChain 中各个工具的定义（定义三个工具、工具一：实现常规问题的对话回答 工具二：实现菜品查询问题对话 工具三：实现距离范围配送问题对话）
"""
import os
import logging
from typing import List, Dict, Any

from project.service.diancan_service import check_delivery_range
from project.tools.llm_tool import call_llm
from project.tools.pinecone_tool import search_menu_items_with_ids

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()
from langchain_core.tools import tool, ToolException

# 存储历史会话的全局变量
conversation_general_history: List[Dict[str, str]] = []
conversation_menu_history: List[Dict[str, str]] = []


def load_prompt_template(prompt_file_name) -> str:
    """加载指定目录的提示词文件"""

    try:
        # 1.定位到当前文件的路径
        current_file_path = os.path.abspath(__file__)
        current_file_dir = os.path.dirname(current_file_path)
        project_dir = os.path.dirname(current_file_dir)

        # 2. 拼接提示词完整路径
        prompt_path = os.path.join(project_dir, "prompt", f'{prompt_file_name}.txt')

        # 3.读取指定路径文件下的文件
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception as e:
        logger.error(f"加载提示词文件失败: {e}")
        return "无法加载提示词内容"

@tool(description="用于处理常规问题，如餐厅介绍、营业时间和联系方式、优惠活动和会员服务等")
def general_inquiry(query: str) -> str:
    """
        常规问询工具

        处理用户的一般性问题，包括但不限于：
        - 餐厅介绍和服务信息
        - 营业时间和联系方式
        - 优惠活动和会员服务
        - 其他非菜品相关的咨询

        Args:
            query: 用户的问询内容
            context: 可选的上下文信息，用于提供更精准的回复

        Returns:
            str: 针对用户问询的智能回复

        Raises:
            ToolException: 当处理查询时发生错误
        """
    try:
        # 1.加载常规问题的提示词
        prompt_template = load_prompt_template("general_inquiry")
    
        # 构建历史会话上下文
        if conversation_general_history:
            context_parts = []
            for i, conv in enumerate(conversation_general_history[-5:], 1):  # 只保留最近 5 轮对话
                context_parts.append(f"第{i}轮对话:\n用户：{conv['query']}\n助手：{conv['response']}")
            context = "\n\n".join(context_parts)
        else:
            context = ""
            
        full_query = (f"当前历史对话的内容\n\n{context}\n当前用户问题:\n\n{query}\n"
                      f",请基于以上的上下文信息来回答用户问题" if context else f"当前没有历史对话，当前用户问题:\n\n{query}\n，请基于一般信息来回答用户问题")
    
        # 2.调用 LLM
        llm_response = call_llm(full_query, prompt_template)
    
        # 将当前对话添加到历史记录
        conversation_general_history.append({"query": query, "response": llm_response})
            
        # 限制历史记录长度，避免过长（保留最近 10 轮）
        if len(conversation_general_history) > 10:
            conversation_general_history.pop(0)
    
        # 3.直接返回
        return llm_response
    except Exception as e:
        return ToolException(f"处理查询时发生错误: {e}")

@tool(description="用于处理菜品查询问题，如菜品介绍、价格、utrition信息、推荐建议等")
def menu_inquiry(query: str) -> Dict[str, Any]:
    """
    智能菜品咨询工具

    专门处理与菜品相关的所有查询，包括：
    - 菜品介绍和详细信息
    - 价格和营养信息
    - 菜品推荐和搭配建议
    - 过敏原和饮食限制相关问题
    - 菜品可用性和特色介绍

    该工具会自动通过语义搜索找到最相关的菜品信息，然后基于这些信息回答用户问题。

    Args:
        query: 用户关于菜品的具体问题

    Returns:
        Dict[str, Any]: 包含推荐建议和菜品ID的字典
        {
            "recommendation": "基于菜品信息的推荐建议",
            "menu_ids": ["菜品ID1", "菜品ID2"]
        }

    Raises:
        ToolException: 当处理菜品查询时发生错误
    """

    try:
        # 1.加载菜品查询的提示词
        prompt_template = load_prompt_template("menu_inquiry")
        # 2.上下文（向量数据库）
        similar_result = search_menu_items_with_ids(query)
        if similar_result and similar_result['content']:
            menu_contents_context = '\n'.join([f"{item}" for item in similar_result['content']])
            full_query = f"当前从向量数据库中检索到的菜品信息为：\n{menu_contents_context}\n\n当前用户问题:\n{query}\n\n，请基于以上检索到的菜品信息，回答用户提出的相关问题"
        else:
            full_query = f"当前没有从向量数据库中检索到相关菜品信息，\n\n当前用户问题:\n{query}\n\n，请基于一般的菜品知识信息，回答用户提出的相关问题"

        # 实现历史对话
        context = ""
        if conversation_menu_history:
            context_parts = []
            for i, conv in enumerate(conversation_menu_history[-5:], 1):  # 只保留最近 5 轮对话
                context_parts.append(f"第{i}轮对话:\n用户：{conv['query']}\n助手：{conv['response']}")
            context = "\n\n".join(context_parts)
        final_query = (f"当前历史对话的内容\n\n{context}\n当前用户问题:\n\n{full_query}\n"
                       f",请基于以上的上下文信息来回答用户问题" if context else f"当前没有历史对话，当前用户问题:\n\n{full_query}\n，请基于一般信息来回答用户问题")

        # 3.返回结果
        llm_response = call_llm(final_query, prompt_template)

        conversation_menu_history.append({"query": query, "response": llm_response})

        # 限制历史记录长度，避免过长（保留最近 10 轮）
        if len(conversation_general_history) > 10:
            conversation_general_history.pop(0)

        # 4.封装字典结构返回
        return {
            "recommendation": llm_response,
            "menu_ids": similar_result['ids']
        }

    except Exception as e:
        raise ToolException(f"处理查询时发生错误: {e}")


@tool(description="用于检查配送范围，并返回配送时间和距离信息")
def delivery_check_tool(address: str, travel_mode: str) -> str:
    """
    配送范围检查工具

    检查指定地址是否在配送范围内，并提供距离信息。

    Args:
        address: 配送地址
        travel_mode: 距离计算方式 (1=步行距离, 2=骑行距离, 3=驾车距离)

    Returns:
        str: 配送检查结果的格式化信息

    Raises:
        ToolException: 当配送检查失败时
    """

    # 不需要调用任何模型（靠模型算距离，不靠谱） 调用自己封装好的配送范围查询的函数

    try:
        # 1.调用配送范围查询的函数
        check_delivery_range_result = check_delivery_range(address, travel_mode)

        # 2.处理数据直接返回
        if check_delivery_range_result['success'] == 'success':
            status_text = "✅ 可以配送" if check_delivery_range_result["in_range"] else "❌ 超出配送范围"

            response = f"""
                    配送信息查询结果：

                    配送地址：{check_delivery_range_result['formatted_address']}
                    配送距离：{check_delivery_range_result['distance']}公里 (骑电动车))
                    配送状态：{status_text}
                                """.strip()

        else:
            response = f"❌ 配送查询失败：{check_delivery_range_result['message']}"

        return response
    except Exception as e:
        raise ToolException(f"配送检查失败: {e}")


if __name__ == '__main__':
    print("\n1.常规问题工具的测试")

    # 1.参数用字符串（工具参数只有一个）
    # general_inquiry_result = general_inquiry.invoke("请问您们餐厅的营业时间是什么时候?")
    #
    # menu_inquiry_result = menu_inquiry.invoke({"query":"我要吃川菜，请推荐一些川菜"})

    delivery_check_tool_result = delivery_check_tool.invoke({"address":"请问海淀区武汉大学能配送到吗？", "travel_mode": "2"})

    # print(f"常规问题工具结果：{general_inquiry_result}")
    # print(f"菜单咨询工具结果：{menu_inquiry_result}")
    print(f"配送检查工具结果：{delivery_check_tool_result}")











