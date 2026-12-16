import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiohttp import ClientSession, ClientTimeout, web
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


async def translate_text(text: str) -> str | None:
  """Переводит русский текст на английский, а английский — на русский."""
  if not GEMINI_API_KEY:
    logging.error("Не задана переменная окружения GEMINI_API_KEY")
    return None

  url = (
      f"https://generativelanguage.googleapis.com/v1beta/models/"
      f"{GEMINI_MODEL}:generateContent"
  )
  headers = {
      "Content-Type": "application/json",
      "x-goog-api-key": GEMINI_API_KEY,
  }
  payload = {
      "systemInstruction": {
          "parts": [{
              "text": (
                  "You are a fast bidirectional translator between Russian and "
                  "English. If the input text is in Russian, translate it to "
                  "English. If the input text is in English, translate it to "
                  "Russian. Return ONLY the translated text without "
                  "explanations, quotes, or extra formatting."
              )
          }]
      },
      "contents": [{
          "role": "user",
          "parts": [{"text": text}],
      }],
      "generationConfig": {
          "temperature": 0.2,
      },
  }

  timeout = ClientTimeout(total=12)
  async with ClientSession(timeout=timeout) as session:
    async with session.post(url, headers=headers, json=payload) as resp:
      body = await resp.text()
      if resp.status != 200:
        logging.error(f"Gemini API вернул статус {resp.status}: {body[:300]}")
        return None

      data = await resp.json(content_type=None)
      candidates = data.get("candidates") or []
      if not candidates:
        logging.warning(f"Gemini API вернул пустой candidates: {body[:300]}")
        return None

      parts = (candidates[0].get("content") or {}).get("parts") or []
      translated = "".join(p.get("text", "") for p in parts).strip()
      return translated or None


@dp.message(CommandStart())
async def start_handler(message: types.Message):
  await message.answer(
      "Привет! Я бот-переводчик (Русский ↔ Английский).\n\n"
      "Отправь текст на русском — переведу на английский.\n"
      "Отправь текст на английском — переведу на русский!"
  )


@dp.message()
async def translate_handler(message: types.Message):
  text = (message.text or "").strip()
  if not text:
    return

  try:
    translated = await translate_text(text)
    if translated:
      await message.answer(translated)
    else:
      await message.answer(
          "К сожалению, не удалось перевести сообщение. Попробуйте еще раз."
      )
  except Exception as e:
    logging.error(f"Ошибка в translate_handler: {repr(e)}")
    await message.answer(
        "К сожалению, не удалось перевести сообщение. Попробуйте еще раз."
    )


# Заглушка веб-сервера для Render Free Web Service
async def handle(request):
  return web.Response(text="Bot is running!")


async def main():
  app = web.Application()
  app.router.add_get("/", handle)
  runner = web.AppRunner(app)
  await runner.setup()
  port = int(os.environ.get("PORT", 8080))
  site = web.TCPSite(runner, "0.0.0.0", port)
  await site.start()

  print("Бот и веб-сервер запущены!")
  await dp.start_polling(bot)


if __name__ == "__main__":
  asyncio.run(main())
