"""通知服务 —— 微信工作群/飞书/短信"""
import httpx
from app.core.config import settings

async def send_wechat_message(text: str):
    """发送微信工作群机器人消息"""
    if not settings.WECHAT_WEBHOOK_URL:
        return
    async with httpx.AsyncClient() as client:
        await client.post(settings.WECHAT_WEBHOOK_URL, json={
            "msgtype": "text",
            "text": {"content": text}
        })

async def send_feishu_message(text: str):
    """发送飞书机器人消息"""
    if not settings.FEISHU_WEBHOOK_URL:
        return
    async with httpx.AsyncClient() as client:
        await client.post(settings.FEISHU_WEBHOOK_URL, json={
            "msg_type": "text",
            "content": {"text": text}
        })

async def notify_cleaning_task(room_number: str, task_id: str):
    """通知清洁任务"""
    msg = f"【清洁任务】房间 {room_number} 需要打扫\n任务编号: {task_id}\n请尽快处理"
    await send_wechat_message(msg)
    await send_feishu_message(msg)

async def notify_cleaning_complete(room_number: str, cleaner: str):
    """通知清洁完成"""
    msg = f"【清洁完成】房间 {room_number} 已打扫完毕\n清洁员: {cleaner}\n房间已自动归位上架"
    await send_wechat_message(msg)
    await send_feishu_message(msg)

async def notify_alert(alert_type: str, title: str, message: str):
    """发送预警通知"""
    emoji = {"critical": "🔴", "warning": "🟡", "info": "🔵"}
    pre = emoji.get("critical", "⚠️") if "critical" in alert_type.lower() else "⚠️"
    msg = f"{pre} 【预警】{title}\n{message}"
    await send_wechat_message(msg)
    await send_feishu_message(msg)
