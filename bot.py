import discord
from discord.ext import tasks
import requests
import os
from datetime import datetime, timezone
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

# Link naar je logo (https://...png). Upload het logo in Discord, klik er met
# rechts op en kies "Link kopiëren", of gebruik een raw-link van GitHub.
LOGO_URL = "LOGO_URL = "https://raw.githubusercontent.com/hoiapeldoorn-a11y/Momentum-Roleplay/main/momentum_baner.png""

GAME_URL = f"https://www.roblox.com/games/{124237183976108}"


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


class MyClient(discord.Client):
    async def setup_hook(self):
        await start_web_server()


client = MyClient(intents=discord.Intents.default())

status_message = None
record = 0
daily_peak = 0
peak_date = None


def today_local():
    return datetime.now(LOCAL_TZ).date()


def nl(n):
    return f"{n:,}".replace(",", ".")


def box(value):
    return f"```{value}```"


def parse_int(text):
    digits = "".join(c for c in str(text) if c.isdigit())
    return int(digits) if digits else 0


def get_game_data():
    try:
        return requests.get(
            f"https://games.roblox.com/v1/games?universeIds={10779644812}",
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
            url = f"https://games.roblox.com/v1/games/{124237183976108}/servers/Public?limit=100"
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


def make_view():
    view = discord.ui.View()
    view.add_item(discord.ui.Button(
        style=discord.ButtonStyle.link,
        label="Speel Momentum Roleplay",
        url=GAME_URL,
        emoji="🎮"
    ))
    return view


def build_embed(data, servers):
    online = data is not None

    embed = discord.Embed(
        title="Momentum Roleplay Status",
        color=discord.Color.from_rgb(0, 132, 255) if online else discord.Color.red()
    )

    playing = nl(data["playing"]) if online else "-"
    visits = nl(data["visits"]) if online else "-"
    servers_text = nl(servers) if servers is not None else "-"
    status = "🟢 Online" if online else "🔴 Offline"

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
        embed=discord.Embed(title="Momentum Roleplay Status", description="Laden...")
    )


@tasks.loop(minutes=5)
async def update_stats():
    global status_message, record, daily_peak, peak_date

    channel = client.get_channel(1576573838068809838)

    if not channel:
        print(f"Kanaal {1576573838068809838} niet gevonden. Zit de bot in de server en kan hij het kanaal zien?")
        return

    try:
        if status_message is None:
            status_message = await get_status_message(channel)

        data = get_game_data()
        servers = get_server_count() if data is not None else None

        today = today_local()
        if peak_date != today:
            daily_peak = 0
            peak_date = today

        if data is not None:
            playing = data["playing"]
            daily_peak = max(daily_peak, playing)
            record = max(record, playing)

        await status_message.edit(embed=build_embed(data, servers), view=make_view())

    except Exception as e:
        print(f"Fout bij bijwerken: {e}")
        status_message = None


@client.event
async def on_ready():
    print(f"Ingelogd als {client.user}")
    if not update_stats.is_running():
        update_stats.start()


client.run(TOKEN)
