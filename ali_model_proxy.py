import os
import json
import logging
from typing import List, Dict, Any
from flask import Flask, request, jsonify
from flask_cors import CORS
from openai import OpenAI

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)  # 允许跨域请求


# 初始化阿里云大模型客户端
def init_ali_client():
    """初始化阿里云大模型客户端"""
    api_key = "sk-8d92550c2bd54a2f817d05fcf5013921"  # 替换为您的API Key
    base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    client = OpenAI(
        api_key=api_key,
        base_url=base_url
    )
    return client


# 全局客户端实例
ali_client = init_ali_client()


def generate_topic_prompt(keywords: List[str]) -> str:
    """生成话题组合的提示词"""
    prompt = f"""你是一个专业的财经和游戏话题策划专家。请根据以下关键词，组合生成3-5个吸引人的热门话题。

关键词列表：{', '.join(keywords)}

要求：
1. 每个话题要自然流畅，符合网络流行语风格
2. 针对一些游戏（如热门角色名称）、股票（如股票名称）、金融相关的内容要有专业分词和组合能力
3. 话题要结合股票、游戏、大盘、金融等领域的专业知识
4. 每个话题长度在10-20个字之间
5. 话题要具有讨论性和吸引力
6. 输出格式为JSON数组，每个元素是一个话题字符串
7. 只输出一个话题即可

示例格式：
["游戏股大涨，元宇宙概念能否持续火热？", "大盘震荡，散户该如何布局四季度行情？"]

请直接输出JSON数组，不要包含其他解释："""
    return prompt


@app.route('/health', methods=['GET'])
@app.route('/health/', methods=['GET'])  # 支持带斜杠的路径
def health_check():
    """健康检查接口"""
    logger.info(f"健康检查请求: {request.method} {request.path}")
    return jsonify({"status": "healthy", "service": "ali-model-proxy", "port": 5001})


@app.route('/generate_topics', methods=['POST'])
@app.route('/generate_topics/', methods=['POST'])  # 支持带斜杠的路径
def generate_topics():
    """生成话题的接口"""
    try:
        logger.info(f"收到请求: {request.method} {request.path}")
        logger.info(f"请求头: {dict(request.headers)}")
        
        # 获取请求数据
        data = request.get_json()
        if not data or 'keywords' not in data:
            return jsonify({
                "success": False,
                "error": "缺少keywords参数"
            }), 400

        keywords = data['keywords']

        if not isinstance(keywords, list) or len(keywords) == 0:
            return jsonify({
                "success": False,
                "error": "keywords必须是非空列表"
            }), 400

        logger.info(f"收到关键词生成请求，关键词数量：{len(keywords)}")
        logger.info(f"关键词：{keywords}")

        # 生成提示词
        prompt = generate_topic_prompt(keywords)

        # 调用阿里云大模型
        completion = ali_client.chat.completions.create(
            model="qwen-plus",  # 使用qwen-plus模型
            messages=[
                {
                    "role": "system",
                    "content": "你是一个专业的财经和游戏话题策划专家。请根据给定的关键词生成热门话题，输出必须是有效的JSON数组格式。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,  # 控制创造性
            max_tokens=500  # 限制输出长度
        )

        # 解析响应
        response_content = completion.choices[0].message.content

        # 尝试解析JSON
        try:
            # 清理响应内容，提取JSON
            import re
            json_match = re.search(r'\[.*\]', response_content, re.DOTALL)
            if json_match:
                topics_json = json_match.group(0)
                topics = json.loads(topics_json)
            else:
                # 如果无法提取JSON，则按行分割
                lines = [line.strip() for line in response_content.strip().split('\n')
                         if line.strip() and not line.strip().startswith(('```', '['))]
                topics = lines[:1]  # 最多取5个话题
        except json.JSONDecodeError:
            # 如果JSON解析失败，将整个内容作为单个话题
            topics = [response_content.strip()]

        logger.info(f"生成话题成功，数量：{len(topics)}")

        return jsonify({
            "success": True,
            "keywords": keywords,
            "topics": topics,
            "model": completion.model
        })

    except Exception as e:
        logger.error(f"生成话题失败：{str(e)}", exc_info=True)
        return jsonify({
            "success": False,
            "error": f"服务内部错误：{str(e)}"
        }), 500


@app.route('/test', methods=['GET'])
@app.route('/test/', methods=['GET'])  # 支持带斜杠的路径
def test_endpoint():
    """测试接口"""
    return jsonify({
        "service": "Ali Model Proxy Service",
        "version": "1.0.0",
        "port": 5001,
        "endpoints": {
            "GET /health": "健康检查",
            "POST /generate_topics": "生成话题",
            "GET /test": "测试接口"
        }
    })


@app.route('/', methods=['GET'])
def root():
    """根路径"""
    return jsonify({
        "service": "Ali Model Proxy Service",
        "version": "1.0.0",
        "port": 5001,
        "status": "running",
        "endpoints": {
            "GET /health": "健康检查",
            "POST /generate_topics": "生成话题",
            "GET /test": "测试接口"
        }
    })


@app.errorhandler(404)
def not_found(error):
    """404错误处理"""
    logger.warning(f"404错误: {request.method} {request.path}")
    logger.warning(f"可用路径: /health, /generate_topics, /test")
    return jsonify({
        "error": "Not Found",
        "message": f"路径 {request.path} 不存在",
        "available_endpoints": [
            "GET /health",
            "POST /generate_topics",
            "GET /test"
        ]
    }), 404


if __name__ == '__main__':
    # 启动服务
    port = 5001  # 使用5001端口，避免与refresh_hot_topic_client.py的5000端口冲突
    logger.info("正在启动阿里大模型代理服务...")
    logger.info(f"服务地址：http://localhost:{port}")
    logger.info("可用接口：")
    logger.info("  GET  /health           - 健康检查")
    logger.info("  POST /generate_topics  - 生成话题")
    logger.info("  GET  /test             - 测试接口")
    logger.info("")
    logger.info("注意：如果Java后端调用此服务，请确保使用正确的端口号 5001")

    try:
        app.run(
            host='0.0.0.0',
            port=port,
            debug=False  # 生产环境设置为False
        )
    except OSError as e:
        if "Address already in use" in str(e) or "address is already in use" in str(e).lower():
            logger.error(f"端口 {port} 已被占用，请检查是否有其他服务正在使用该端口")
            logger.error("或者修改此脚本使用其他端口号")
        else:
            logger.error(f"启动服务失败: {e}")
        raise