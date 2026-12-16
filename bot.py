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

LINGVA_INSTANCES = [
    "https://lingva.thedaviddelta.com",
    "https://translate.dr460nf1r3.org",
    "https://lingva.garudalinux.org",
    "https://translate.jae.fi",
]


def _lingva_translate(text: str, target_lang: str) -> str | None:
  source_lang = "ru" if target_lang == "en" else "en"
  encoded_query = requests.utils.quote(text, safe="")

  for base_url in LINGVA_INSTANCES:
    url = f"{base_url}/api/v1/{source_lang}/{target_lang}/{encoded_query}"
    try:
      response = requests.get(url, headers=HEADERS, timeout=8)
      if response.status_code != 200:
        logging.warning(
            f"Lingva {base_url} вернул статус {response.status_code}"
        )
        continue
      data = response.json()
      translated = (data.get("translation") or "").strip()
      if translated:
        return translated
    except Exception as e:
      logging.warning(f"Ошибка запроса к {base_url}: {repr(e)}")
  return None


def translate_text(text: str, target_lang: str) -> str | None:
  """Перевод через публичные инстансы Lingva Translate."""
  return _lingva_translate(text, target_lang)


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
