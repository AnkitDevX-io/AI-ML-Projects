# import requests
# import config
# from datetime import datetime
# import os

# def send_telegram_alert(cam_id, event_type, video_url=None, video_path=None, snapshot_path=None):
#     """
#     Send comprehensive Telegram alert with video and snapshot.
    
#     Args:
#         cam_id: Camera identifier
#         event_type: Type of event detected
#         video_url: Cloudinary URL (if available)
#         video_path: Local video file path (fallback)
#         snapshot_path: Path to snapshot image (optional)
#     """
#     bot_token = config.TELEGRAM.get("bot_token")
#     chat_id = config.TELEGRAM.get("chat_id")
    
#     if not bot_token or not chat_id:
#         print("⚠️ Telegram credentials not configured")
#         return False
    
#     # Format timestamp
#     timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
#     # Determine event emoji
#     event_emoji = get_event_emoji(event_type)
    
#     # Build message
#     message = (
#         f"{event_emoji} *AI SURVEILLANCE ALERT*\n\n"
#         f"🎥 *Camera:* `{cam_id}`\n"
#         f"⚠️ *Event:* *{event_type}*\n"
#         f"🕐 *Time:* `{timestamp}`\n"
#     )
    
#     # Add storage info
#     if video_url:
#         message += f"☁️ *Status:* Cloud Stored\n"
#         message += f"\n📹 *Watch Video:*\n{video_url}\n"
#     elif video_path:
#         message += f"💾 *Status:* Local Storage Only\n"
    
#     # Add action recommendations
#     message += f"\n{get_action_recommendation(event_type)}"
    
#     try:
#         # Send snapshot first (if available)
#         if snapshot_path and os.path.exists(snapshot_path):
#             send_telegram_photo(bot_token, chat_id, snapshot_path, f"📸 Snapshot from {cam_id}")
        
#         # Send text alert
#         url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
#         payload = {
#             "chat_id": chat_id,
#             "text": message,
#             "parse_mode": "Markdown",
#             "disable_web_page_preview": False  # Show video preview
#         }
        
#         response = requests.post(url, data=payload, timeout=10)
        
#         if response.status_code == 200:
#             print(f"📲 Telegram alert sent successfully!")
            
#             # Send video file if no cloud URL and local file exists
#             if not video_url and video_path and os.path.exists(video_path):
#                 send_telegram_video(bot_token, chat_id, video_path, f"{event_type} - {cam_id}")
            
#             return True
#         else:
#             print(f"❌ Telegram alert failed: {response.status_code} - {response.text}")
#             return False
            
#     except requests.exceptions.Timeout:
#         print("❌ Telegram alert timeout")
#         return False
#     except Exception as e:
#         print(f"❌ Telegram alert failed: {e}")
#         return False


# def send_telegram_photo(bot_token, chat_id, photo_path, caption=""):
#     """Send photo to Telegram"""
#     try:
#         url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
        
#         with open(photo_path, 'rb') as photo:
#             files = {'photo': photo}
#             data = {
#                 'chat_id': chat_id,
#                 'caption': caption,
#                 'parse_mode': 'Markdown'
#             }
#             response = requests.post(url, files=files, data=data, timeout=30)
            
#         if response.status_code == 200:
#             print(f"📸 Snapshot sent to Telegram")
#             return True
#         else:
#             print(f"⚠️ Snapshot send failed: {response.status_code}")
#             return False
            
#     except Exception as e:
#         print(f"⚠️ Error sending snapshot: {e}")
#         return False


# def send_telegram_video(bot_token, chat_id, video_path, caption=""):
#     """Send video file to Telegram (for videos without cloud URL)"""
#     try:
#         # Check file size (Telegram limit: 50MB for videos)
#         file_size = os.path.getsize(video_path)
#         max_size = 50 * 1024 * 1024  # 50MB in bytes
        
#         if file_size > max_size:
#             print(f"⚠️ Video too large for Telegram ({file_size/1024/1024:.1f}MB > 50MB)")
#             return False
        
#         url = f"https://api.telegram.org/bot{bot_token}/sendVideo"
        
#         print(f"📤 Uploading video to Telegram ({file_size/1024/1024:.1f}MB)...")
        
#         with open(video_path, 'rb') as video:
#             files = {'video': video}
#             data = {
#                 'chat_id': chat_id,
#                 'caption': caption,
#                 'parse_mode': 'Markdown',
#                 'supports_streaming': True
#             }
#             response = requests.post(url, files=files, data=data, timeout=120)
        
#         if response.status_code == 200:
#             print(f"📹 Video sent to Telegram")
#             return True
#         else:
#             print(f"⚠️ Video send failed: {response.status_code}")
#             return False
            
#     except Exception as e:
#         print(f"⚠️ Error sending video: {e}")
#         return False


# def send_telegram_document(bot_token, chat_id, file_path, caption=""):
#     """Send file as document to Telegram (for large videos)"""
#     try:
#         url = f"https://api.telegram.org/bot{bot_token}/sendDocument"
        
#         with open(file_path, 'rb') as document:
#             files = {'document': document}
#             data = {
#                 'chat_id': chat_id,
#                 'caption': caption,
#                 'parse_mode': 'Markdown'
#             }
#             response = requests.post(url, files=files, data=data, timeout=120)
        
#         if response.status_code == 200:
#             print(f"📄 Document sent to Telegram")
#             return True
#         else:
#             return False
            
#     except Exception as e:
#         print(f"⚠️ Error sending document: {e}")
#         return False


# def get_event_emoji(event_type):
#     """Get appropriate emoji for event type"""
#     event_type_lower = event_type.lower()
    
#     if "fight" in event_type_lower:
#         return "🥊"
#     elif "crowd" in event_type_lower:
#         return "👥"
#     elif "accident" in event_type_lower:
#         return "🚨"
#     elif "traffic" in event_type_lower:
#         return "🚗"
#     elif "fire" in event_type_lower:
#         return "🔥"
#     elif "weapon" in event_type_lower:
#         return "⚠️"
#     elif "theft" in event_type_lower or "robbery" in event_type_lower:
#         return "🚔"
#     else:
#         return "📹"


# def get_action_recommendation(event_type):
#     """Get recommended action based on event type"""
#     event_type_lower = event_type.lower()
    
#     if "fight" in event_type_lower:
#         return "⚡ *Recommended Action:* Security intervention required"
#     elif "crowd" in event_type_lower:
#         return "⚡ *Recommended Action:* Monitor situation closely"
#     elif "accident" in event_type_lower:
#         return "⚡ *Recommended Action:* Emergency services may be needed"
#     elif "traffic" in event_type_lower:
#         return "⚡ *Recommended Action:* Traffic management required"
#     elif "fire" in event_type_lower:
#         return "🚨 *URGENT:* Alert fire department immediately"
#     elif "weapon" in event_type_lower:
#         return "🚨 *URGENT:* Alert law enforcement immediately"
#     else:
#         return "⚡ *Recommended Action:* Review footage and assess"


# def send_system_status(status_message):
#     """Send system status update to Telegram"""
#     bot_token = config.TELEGRAM.get("bot_token")
#     chat_id = config.TELEGRAM.get("chat_id")
    
#     if not bot_token or not chat_id:
#         return False
    
#     timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
#     message = f"🤖 *System Status Update*\n\n{status_message}\n\n🕐 `{timestamp}`"
    
#     try:
#         url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
#         payload = {
#             "chat_id": chat_id,
#             "text": message,
#             "parse_mode": "Markdown"
#         }
#         response = requests.post(url, data=payload, timeout=10)
#         return response.status_code == 200
#     except:
#         return False


# def send_daily_summary(total_events, event_breakdown):
#     """Send daily summary report to Telegram"""
#     bot_token = config.TELEGRAM.get("bot_token")
#     chat_id = config.TELEGRAM.get("chat_id")
    
#     if not bot_token or not chat_id:
#         return False
    
#     timestamp = datetime.now().strftime("%Y-%m-%d")
    
#     message = (
#         f"📊 *Daily Surveillance Report*\n"
#         f"📅 Date: `{timestamp}`\n\n"
#         f"📈 *Total Events:* {total_events}\n\n"
#         f"*Event Breakdown:*\n"
#     )
    
#     for event_type, count in event_breakdown.items():
#         emoji = get_event_emoji(event_type)
#         message += f"{emoji} {event_type}: {count}\n"
    
#     try:
#         url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
#         payload = {
#             "chat_id": chat_id,
#             "text": message,
#             "parse_mode": "Markdown"
#         }
#         response = requests.post(url, data=payload, timeout=10)
#         return response.status_code == 200
#     except:
#         return False


# # Test function
# if __name__ == "__main__":
#     print("🧪 Testing Telegram alert...")
#     send_telegram_alert(
#         cam_id="CAM_TEST",
#         event_type="System Test",
#         video_url="https://example.com/test.mp4"
#     )