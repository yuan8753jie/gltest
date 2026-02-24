# Gemini Live 实时语音对话 Demo

基于 Google Gemini 2.0 Multimodal Live API 的实时语音对话演示。

## 快速开始

1. 安装依赖：
```bash
pip install -r requirements.txt
```

2. 设置 API Key：
```bash
export GEMINI_API_KEY="your_api_key_here"
```

3. 运行服务：
```bash
python server.py
```

4. 打开浏览器访问 http://localhost:8000

## 使用方法

- 按住麦克风按钮说话
- 松开按钮后等待 AI 回复
- AI 会以语音形式回复

## 技术栈

- 后端：FastAPI + WebSocket
- 前端：原生 JavaScript + Web Audio API
- AI：Google Gemini 2.0 Flash Multimodal Live API
