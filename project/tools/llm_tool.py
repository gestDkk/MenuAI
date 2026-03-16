"""
llm_tool模块

该模块提供了通用的llm调用
将llm调用进行封装,在后续调用时只需调用call_llm即可

"""
import os
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

load_dotenv()

def call_llm(query:str, system_instruction:str) -> str:
    """
    调用llm模型
    :param query: 用户输入的查询内容
    :param system_instruction: 系统提示
    :return: llm模型返回的答案
    """

    # 1.获取到模型的信息
    api_key = os.getenv("DASHSCOPE_API_KEY")
    api_base = os.getenv("DASHSCOPE_API_BASE")
    model_name = os.getenv("LLM_MODE")

    if not api_key or not api_base or not model_name:
        raise ValueError("请检查环境变量是否配置正确")

    # 2.定义模型实例(llm)
    llm = ChatOpenAI(
        model_name=model_name,
        openai_api_key=api_key,
        openai_api_base=api_base,
    )

    # 3.定义提示词模板
    chat_prompt_template = ChatPromptTemplate.from_messages( [
        ("system", "{system_instruction}"),
        ("human", "{query}")
    ])

    # 4.定义链
    chain = chat_prompt_template | llm

    # 5.执行链

    response = chain.invoke({"query": query, "system_instruction": system_instruction})

    return response.content

if __name__ == '__main__':
    print(call_llm(query="请帮我写一个关于机器学习的代码", system_instruction="你是一个AI助手"))
