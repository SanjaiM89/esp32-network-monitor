import pytest
import pytest_asyncio
import time

from app.config import Settings
from app.db import connect, ensure_source
from app.state import AppContext
from app.telegram_bot import TelegramBot


@pytest_asyncio.fixture
async def ctx(tmp_path):
    db = await connect(str(tmp_path / "bot.db"))
    settings = Settings(_env_file=None, database_path=str(tmp_path / "bot.db"))
    context = AppContext(db, settings)
    yield context
    await db.close()


def make_bot(ctx, allowed=(111,)):
    bot = TelegramBot(ctx, "123:test", set(allowed))
    sent = []

    async def fake_send(chat_id, text):
        sent.append((chat_id, text))

    bot.send = fake_send
    return bot, sent


def message(text, user_id=111, chat_id=5):
    return {"message": {"text": text, "chat": {"id": chat_id}, "from": {"id": user_id}}}


@pytest.mark.asyncio
async def test_unauthorized_user_gets_no_network_info(ctx):
    bot, sent = make_bot(ctx)
    await bot.handle_update(message("/status", user_id=999))
    assert len(sent) == 1
    text = sent[0][1]
    assert "Unauthorized" in text
    assert "999" in text
    assert "NETWORK MONITOR STATUS" not in text
    assert "Wi-Fi" not in text


@pytest.mark.asyncio
async def test_status_command_is_answered(ctx):
    bot, sent = make_bot(ctx)
    await bot.handle_update(message("/status"))
    assert len(sent) == 1
    assert "NETWORK MONITOR STATUS" in sent[0][1]
    assert "Unavailable" in sent[0][1]  # no counter sources in an empty DB


@pytest.mark.asyncio
async def test_other_commands(ctx):
    bot, sent = make_bot(ctx)
    for cmd in ("/start", "/help", "/devices", "/usage", "/speed"):
        await bot.handle_update(message(cmd))
    assert len(sent) == 5
    assert "Commands" in sent[0][1]
    assert "Available commands" in sent[1][1]
    assert "No devices" in sent[2][1]
    assert "DATA CONSUMPTION" in sent[3][1]
    assert "LIVE NETWORK SPEED" in sent[4][1]


@pytest.mark.asyncio
async def test_unknown_command(ctx):
    bot, sent = make_bot(ctx)
    await bot.handle_update(message("/nonsense"))
    assert "Unknown command" in sent[0][1]


@pytest.mark.asyncio
async def test_history_command_reads_stored_buckets(ctx):
    source_id = await ensure_source(ctx.db, "esp32", "esp32-history", "test esp32")
    bucket = int(time.time()) // 300 * 300
    await ctx.db.execute(
        "INSERT INTO usage_buckets(source_id, bucket_start, rx_bytes, tx_bytes, samples) "
        "VALUES (?, ?, ?, ?, 1)", (source_id, bucket, 2_000_000, 500_000))
    await ctx.db.commit()

    bot, sent = make_bot(ctx)
    await bot.handle_update(message("/history"))
    text = sent[0][1]
    assert "HISTORY" in text
    assert "2.00 MB" in text and "500.00 KB" in text
    assert "ESP32 interface only" in text


@pytest.mark.asyncio
async def test_non_command_ignored(ctx):
    bot, sent = make_bot(ctx)
    await bot.handle_update(message("hello there"))
    assert sent == []
