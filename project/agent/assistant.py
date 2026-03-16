"""
智能点餐助手主程序

该程序构建了一个包含工具选择功能的LLM系统(相当于LangChain中的Agent角色)，能够：
1. 自动选择合适的工具（常规咨询、菜品推荐、配送范围检查）
2. 调用相应工具并返回结果
3. 提供自然、友好的对话体验
"""
from json import JSONDecodeError
from typing import Dict, Any

from project.agent.mcp import general_inquiry, menu_inquiry, delivery_check_tool
from project.tools.llm_tool import call_llm
import json
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()


class SmartRestaurantAssistant:
    """小助手类"""
    def __init__(self):
        self.tools = {
            "general_inquiry": general_inquiry,
            "menu_inquiry": menu_inquiry,
            "delivery_check_tool": delivery_check_tool
        }

        self.instruction = """
        你是一个智能餐厅助手的意图分析器。
        请分析用户问题意图，并且选择最合适的工具来处理：

        工具说明：
        1. general_inquiry: 处理餐厅常规咨询（营业时间、地址、电话、优惠活动、预约等）
        2. menu_inquiry: 处理智能菜品推荐和咨询（推荐菜品、介绍菜品、询问菜品信息、点餐等）
        3. delivery_check_tool: 处理配送范围检查（查询某个地址是否在配送范围内、能否送达等）

        你必须严格按照以下JSON格式返回，不要包含任何其他文字：
        {
            "tool_name": "工具名称",
             "format_query": "处理后的用户问题"
        }

        正确示例：
        用户："你们几点营业？" -&gt; {"tool_name": "general_inquiry", "format_query": "营业时间"}
        用户："推荐川菜系列的菜品" -&gt; {"tool_name": "menu_inquiry", "format_query": "推荐川菜"}
        用户："能送到武汉大学吗？" -&gt; {"tool_name": "delivery_check_tool", "format_query": "武汉大学"}

        重要规则：
        - 只返回纯JSON，不要有任何额外字符和解释
        - 确保JSON格式完全正确
        - tool_name必须是以下之一：general_inquiry, menu_inquiry, delivery_check_tool
        - format_query要简洁明了地概括用户问题

        记住：如果你错误的选择工具，系统将会出现崩溃。
        """

        self.max_retries = 3


    def _clean_llm_response(self,llm_response_content:str) -> str:
        """清洗模型结果"""

        # 1.处理markdown格式的json
        if llm_response_content.startswith("```json"):
            llm_response_content = llm_response_content[7:]
        if llm_response_content.endswith("```"):
            llm_response_content = llm_response_content[:-3]

        # 2.处理json的嵌套（有效的json）的位置  '{'tool_name':{'name':'tom'},'format_query':'营业时间'}'
        star_index = llm_response_content.find("{")
        end_index = llm_response_content.rfind("}")

        # 3.获取有效的json
        if star_index != -1 and end_index != -1 and end_index > star_index:
            clean_response = llm_response_content[star_index:end_index+1]
            return clean_response

        raise ValueError(f"{llm_response_content}不是一个有效的json")


    def _analyze_intention(self,user_query:str,last_error:str) -> Dict[str,Any]:
        """意图分析"""
        instruction = self.instruction

        # 1.是否有错误
        if last_error:
            instruction += f"\n\n上次解析失败，错误信息：{last_error}\n请根据错误信息修正JSON格式，确保返回正确的JSON。"

        llm_response_str = call_llm(user_query,instruction)

        # 清理数据
        clean_llm_response = self._clean_llm_response(llm_response_str)

        # 解析模型的结果(反序列化)
        llm_response_dict = json.loads(clean_llm_response)

        return llm_response_dict


    def _fallback_intent_analysis(self, uses_query: str) -> Dict[str, str]:
        """兜底意图分析  降级"""
        logger.info("使用兜底意图分析")
        # 配送相关关键词
        delivery_keywords = ["配送", "送达", "送到", "送货", "外卖", "地址", "区域", "范围"]
        # 菜单相关关键词
        menu_keywords = ["菜单", "菜品", "推荐", "点餐", "招牌", "特色", "什么好吃", "有什么菜"]

        # 检查配送意图
        if any(keyword in uses_query for keyword in delivery_keywords):
            return {"tool_name": "delivery_check_tool", "format_query": uses_query}
        # 检查菜单意图
        elif any(keyword in uses_query for keyword in menu_keywords):
            return {"tool_name": "menu_inquiry", "format_query": uses_query}
        # 默认常规咨询
        else:
            return {"tool_name": "general_inquiry", "format_query": uses_query}

    def analyze_intention_with_retry(self,user_query:str) -> Dict[str,Any]:
        """意图分析，如果失败，则重试"""
        logger.info("带重试的意图分析")

        last_error = None
        for i in range(self.max_retries):
            try:
                llm_response_dict = self._analyze_intention(user_query,last_error)
                logger.info(f"✅ 意图分析成功，结果为：{llm_response_dict}")
                return llm_response_dict
            except (ValueError,JSONDecodeError) as e:
                last_error = e
                logger.error(f"❌ 意图分析失败，正在重试...{i+1}/{self.max_retries}")

        logger.error("❌ 意图分析失败，已重试多次")

        # 2.走降级处理
        return self._fallback_intent_analysis(user_query)

    def execute_tool(self,tool_name:str,tool_params:str) -> Dict[str,Any] | str:
        """执行工具"""
        # 1.判断工具是否在工具集中
        tool_obj = self.tools[tool_name]
        if tool_obj is None:
            raise ValueError(f"工具{tool_name}不存在")
        # 2.调用工具
        # 2.1 常规问题工具
        if tool_name == "general_inquiry":
            tool_result = tool_obj.invoke({"query":tool_params})

        # 2.2 菜品推荐问题工具
        elif tool_name == "menu_inquiry":
            tool_result = tool_obj.invoke({"query":tool_params})
        # 2.3 配送范围检查工具
        else:
            tool_result = tool_obj.invoke({"address":tool_params,"travel_mode": "2"})
        # 3.返回结果
        return tool_result

    def invoke(self,user_query:str):
        # 1.分析用户的意图(找工具)
        structured_tool = self.analyze_intention_with_retry(user_query)

        # 2.获取工具的名字
        tool_name = structured_tool["tool_name"]
        # 3.获取工具的参数
        tool_params = structured_tool["format_query"]
        # 4.调用工具
        tool_result = self.execute_tool(tool_name,tool_params)
        # 5.返回工具结果
        return tool_result

def chat_with_assistant(user_query:str):
    """和智能小助手对话"""

    # 1.实例化小助手
    assistant = SmartRestaurantAssistant()

    # 2.调用小助手的聊天方法
    assistant_response = assistant.invoke(user_query)
    print(f"小助手的回答:{assistant_response}")

    # 3.返回小助手的结果
    return assistant_response


if __name__ == '__main__':
    chat_with_assistant(user_query="你们餐厅联系方式是多少？")
