import asyncio
import time
import discord
from discord.ext import tasks
import requests
import os
from datetime import datetime, timezone
import aiohttp
from aiohttp import web

try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("Europe/Amsterdam")
except Exception:
    LOCAL_TZ = timezone.utc

TOKEN = os.getenv("TOKEN")

CHANNEL_ID = 1576573838068809838
PLACE_ID = 124237183976108
UNIVERSE_ID = 10779644812

LOGO_URL = "https://raw.githubusercontent.com/hoiapeldoorn-a11y/Momentum-Roleplay/main/momentum_baner.png"

GAME_URL = f"https://www.roblox.com/games/{PLACE_ID}"

# Breedte van de vakjes. Hoger = langere embed (ongeveer 16 tot 24 werkt goed).
BOX_WIDTH = 20

# Hoeveel seconden iedereen moet wachten tussen twee keer verversen
REFRESH_COOLDOWN = 30

# Render vult dit zelf in met de openbare URL van je service (https://....onrender.com)
KEEP_ALIVE_URL = os.environ.get("RENDER_EXTERNAL_URL")


# --- Web server so Render detects an open port ---
async def handle(request):
    return web.Response(text="Bot is running")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


class StatusView(discord.ui.View):
    """De knoppen onder het bericht: Verversen en Speel."""

    def __init__(self):
        super().__init__(timeout=None)  # timeout=None zodat de knop blijft werken
        self.add_item(discord.ui.Button(
            style=discord.ButtonStyle.link,
            label="Speel Momentum Roleplay",
            url=GAME_URL,
            emoji="🎮"
        ))

    @discord.ui.button(
        label="Verversen",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        custom_id="status_refresh"
    )
    async def refresh(self, interaction: discord.Interaction, button: discord.ui.Button):
        global last_refresh, status_message

        try:
            now = time.monotonic()
            wait = REFRESH_COOLDOWN - (now - last_refresh)
            if wait > 0:
                await interaction.response.send_message(
                    f"⏳ Wacht nog {int(wait) + 1} seconden voordat je opnieuw ververst.",
                    ephemeral=True
                )
                return
            last_refresh = now

            await interaction.response.defer()

            # Na een herstart: Record en Dagpiek teruglezen uit het bericht
            if status_message is None:
                status_message = interaction.message
                restore_from_message(interaction.message)

            embed = await collect_embed()
            await interaction.edit_original_response(embed=embed, view=StatusView())

        except Exception as e:
            print(f"Fout bij verversen: {e}")


class MyClient(discord.Client):
    async def setup_hook(self):
        self.add_view(StatusView())  # zorgt dat de knop ook na een herstart werkt
        await start_web_server()


client = MyClient(intents=discord.Intents.default())

status_message = None
record = 0
daily_peak = 0
peak_date = None
last_refresh = 0.0


def today_local():
    return datetime.now(LOCAL_TZ).date()


def nl(n):
    return f"{n:,}".replace(",", ".")


def box(value):
    # Spaties in het codevak maken elke kolom breder, zodat de embed de volle breedte vult
    return f"```{str(value).center(BOX_WIDTH)}```"


def parse_int(text):
    digits = "".join(c for c in str(text) if c.isdigit())
    return int(digits) if digits else 0


def get_game_data():
    try:
        return requests.get(
            f"https://games.roblox.com/v1/games?universeIds={UNIVERSE_ID}",
            timeout=10
        ).json()["data"][0]
    except Exception as e:
        print(f"Roblox game data fout: {e}")
        return None


def get_server_count():
    try:
        total = 0
        cursor = None
        for _ in range(10):
            url = f"https://games.roblox.com/v1/games/{PLACE_ID}/servers/Public?limit=100"
            if cursor:
                url += f"&cursor={cursor}"
            r = requests.get(url, timeout=10).json()
            total += len(r["data"])
            cursor = r.get("nextPageCursor")
            if not cursor:
                break
        return total
    except Exception as e:
        print(f"Roblox servers fout: {e}")
        return None


def build_embed(data, servers):
    online = data is not None
    game_online = online and data["playing"] > 0

    embed = discord.Embed(
        description="# Momentum Roleplay Status",
        color=discord.Color.from_rgb(0, 132, 255) if game_online else discord.Color.red()
    )

    playing = nl(data["playing"]) if online else "-"
    visits = nl(data["visits"]) if online else "-"
    servers_text = nl(servers) if servers is not None else "-"

    if not online:
        status = "⚠️ Onbekend"
    elif game_online:
        status = "🟢 Online"
    else:
        status = "🔴 Offline"

    embed.add_field(name="Spelers", value=box(playing), inline=True)
    embed.add_field(name="Servers", value=box(servers_text), inline=True)
    embed.add_field(name="Dagpiek", value=box(nl(daily_peak)), inline=True)
    embed.add_field(name="Record", value=box(nl(record)), inline=True)
    embed.add_field(name="Bezoeken", value=box(visits), inline=True)
    embed.add_field(name="Status", value=box(status), inline=True)

    if LOGO_URL:
        embed.set_image(url=LOGO_URL)
        embed.set_footer(text="Laatste update", icon_url=LOGO_URL)
    else:
        embed.set_footer(text="Laatste update")

    # Discord toont dit als "Laatste update • vandaag om HH:MM"
    embed.timestamp = discord.utils.utcnow()
    return embed


async def collect_embed():
    """Haal de nieuwste cijfers op, werk Dagpiek en Record bij en geef de embed terug."""
    global record, daily_peak, peak_date

    # to_thread: de bot blijft reageren terwijl Roblox antwoordt
    data = await asyncio.to_thread(get_game_data)
    servers = None
    if data is not None:
        servers = await asyncio.to_thread(get_server_count)

    today = today_local()
    if peak_date != today:
        daily_peak = 0
        peak_date = today

    if data is not None:
        playing = data["playing"]
        daily_peak = max(daily_peak, playing)
        record = max(record, playing)

    return build_embed(data, servers)


def restore_from_message(msg):
    """Lees Record en Dagpiek terug uit het oude bericht, zodat ze een herstart overleven."""
    global record, daily_peak, peak_date
    if not msg.embeds:
        return
    for f in msg.embeds[0].fields:
        name = f.name.strip()
        if name == "Record":
            record = max(record, parse_int(f.value))
        elif name == "Dagpiek":
            last = (msg.edited_at or msg.created_at).astimezone(LOCAL_TZ).date()
            if last == today_local():
                daily_peak = parse_int(f.value)
                peak_date = last


async def get_status_message(channel):
    """Zoek een eerder bericht van de bot, of maak een nieuw bericht."""
    async for msg in channel.history(limit=50):
        if msg.author == client.user:
            restore_from_message(msg)
            return msg

    return await channel.send(
        embed=discord.Embed(description="# Momentum Roleplay Status\nLaden...")
    )


@tasks.loop(minutes=5)
async def update_stats():
    global status_message

    channel = client.get_channel(CHANNEL_ID)

    if not channel:
        print(f"Kanaal {CHANNEL_ID} niet gevonden. Zit de bot in de server en kan hij het kanaal zien?")
        return

    try:
        if status_message is None:
            status_message = await get_status_message(channel)

        embed = await collect_embed()
        await status_message.edit(embed=embed, view=StatusView())

    except Exception as e:
        print(f"Fout bij bijwerken: {e}")
        status_message = None


@tasks.loop(minutes=10)
async def keep_alive():
    """Bezoek de eigen URL zodat Render de service niet in slaap laat vallen (15 min grens)."""
    if not KEEP_ALIVE_URL:
        return
    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(KEEP_ALIVE_URL) as resp:
                print(f"Keep-alive ping: {resp.status}")
    except Exception as e:
        print(f"Keep-alive fout: {e}")


@client.event
async def on_ready():
    print(f"Ingelogd als {client.user}")
    if not update_stats.is_running():
        update_stats.start()
    if not keep_alive.is_running():
        keep_alive.start()


client.run(TOKEN)
