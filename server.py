"""
Gemini Live 实时语音通话 Demo
持续双向语音对话，无需按钮触发
"""

import asyncio
import base64
import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from google import genai
from google.genai import types

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
client = genai.Client(api_key=GEMINI_API_KEY)

MODEL_ID = "gemini-2.5-flash-native-audio-latest"

# 配置：启用自动语音检测
CONFIG = types.LiveConnectConfig(
    response_modalities=["AUDIO"],
    speech_config=types.SpeechConfig(
        voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                voice_name="Kore"
            )
        )
    ),
    realtime_input_config=types.RealtimeInputConfig(
        automatic_activity_detection=types.AutomaticActivityDetection(
            disabled=False,
            start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_HIGH,
            end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_HIGH,
        )
    ),
    system_instruction=types.Content(
        parts=[types.Part(text="你是一个友好的语音助手。用户接通电话后，请先用简短的中文问候语打招呼（如'你好，有什么可以帮你的？'）。保持回复简洁自然，像正常打电话聊天一样。")]
    )
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not GEMINI_API_KEY:
        print("警告: 未设置 GEMINI_API_KEY")
    else:
        print(f"API Key: {GEMINI_API_KEY[:10]}...")
    yield


app = FastAPI(lifespan=lifespan)


class LiveSession:
    """管理实时通话会话"""

    def __init__(self, websocket: WebSocket):
        self.websocket = websocket
        self.session = None
        self.running = True

    async def start(self):
        try:
            async with client.aio.live.connect(
                model=MODEL_ID,
                config=CONFIG
            ) as session:
                self.session = session
                print("Gemini Live 会话已建立")

                # 发送初始消息触发 AI 打招呼
                await session.send_client_content(
                    turns=types.Content(
                        role="user",
                        parts=[types.Part(text="通话已接通")]
                    ),
                    turn_complete=True
                )

                # 并行运行接收和发送
                receive_task = asyncio.create_task(self.receive_audio())
                send_task = asyncio.create_task(self.send_responses())

                done, pending = await asyncio.wait(
                    [receive_task, send_task],
                    return_when=asyncio.FIRST_COMPLETED
                )

                for task in pending:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass

        except Exception as e:
            print(f"会话错误: {e}")
            try:
                await self.websocket.send_json({"type": "error", "data": str(e)})
            except:
                pass

    async def receive_audio(self):
        """持续接收客户端音频"""
        try:
            while self.running:
                data = await self.websocket.receive_text()
                message = json.loads(data)

                if message.get("type") == "audio":
                    audio_data = base64.b64decode(message["data"])
                    # 发送实时音频输入（Gemini 会自动检测语音活动）
                    await self.session.send_realtime_input(
                        media=types.Blob(
                            mime_type="audio/pcm",
                            data=audio_data
                        )
                    )

        except WebSocketDisconnect:
            print("客户端断开")
            self.running = False
        except Exception as e:
            print(f"接收错误: {e}")
            self.running = False

    async def send_responses(self):
        """持续发送 Gemini 响应给客户端"""
        try:
            while self.running:
                async for response in self.session.receive():
                    if not self.running:
                        return

                    # 发送音频
                    if response.data:
                        audio_base64 = base64.b64encode(response.data).decode()
                        await self.websocket.send_json({
                            "type": "audio",
                            "data": audio_base64
                        })

                    # 发送文本
                    if response.text:
                        await self.websocket.send_json({
                            "type": "text",
                            "data": response.text
                        })

                    # 回合完成
                    if hasattr(response, 'server_content') and response.server_content:
                        if getattr(response.server_content, 'turn_complete', False):
                            await self.websocket.send_json({"type": "turn_complete"})
                            print("回合完成，继续监听...")

        except Exception as e:
            print(f"发送错误: {e}")
            self.running = False


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("客户端已连接")

    session = LiveSession(websocket)
    await session.start()

    print("通话结束")


@app.get("/")
async def root():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    import uvicorn
    print("启动 Gemini Live 实时通话服务...")
    print("访问 http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
