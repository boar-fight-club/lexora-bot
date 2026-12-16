import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiohttp import web
from dotenv import load_dotenv
import requests

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def _google_translate(text: str, target_lang: str) -> str | None:
  url = "https://translate.googleapis.com/translate_a/single"
  params = {
      "client": "gtx",
      "sl": "auto",
      "tl": target_lang,
      "dt": "t",
      "q": text,
  }
  response = requests.get(url, params=params, headers=HEADERS, timeout=8)
  if response.status_code != 200:
    logging.warning(
        f"Google Translate вернул статус {response.status_code}: {response.text[:200]}"
    )
    return None

  data = response.json()
  if not data or not data[0]:
    return None
  result = "".join([item[0] for item in data[0] if item and item[0]]).strip()
  return result or None


def _mymemory_translate(text: str, target_lang: str) -> str | None:
  source_lang = "ru" if target_lang == "en" else "en"
  url = "https://api.mymemory.translated.net/get"
  params = {"q": text, "langpair": f"{source_lang}|{target_lang}"}
  response = requests.get(url, params=params, headers=HEADERS, timeout=8)
  if response.status_code != 200:
    logging.warning(f"MyMemory вернул статус {response.status_code}")
    return None

  data = response.json()
  translated = (
      data.get("responseData", {}).get("translatedText", "") or ""
  ).strip()
  if not translated or translated.upper() == "INVALID LANGUAGE PAIR":
    return None
  return translated


def translate_text(text: str, target_lang: str) -> str | None:
  """Перевод через Google Translate с резервным запросом на MyMemory."""
  try:
    res = _google_translate(text, target_lang)
    if res:
      return res
  except Exception as e:
    logging.error(f"Ошибка Google Translate ({target_lang}): {repr(e)}")

  try:
    return _mymemory_translate(text, target_lang)
  except Exception as e:
    logging.error(f"Ошибка резервного переводчика ({target_lang}): {repr(e)}")

  return None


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
    # Сначала пробуем перевести на английский
    translated = await asyncio.to_thread(translate_text, text, "en")

    # Если текст уже на английском (не изменился или пустой) — переводим на русский
    if not translated or translated.strip().lower() == text.lower():
      translated = await asyncio.to_thread(translate_text, text, "ru")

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
