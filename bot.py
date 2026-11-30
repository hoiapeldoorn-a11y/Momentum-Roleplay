import discord
from discord.ext import tasks
import requests
import os
from aiohttp import web

TOKEN = os.getenv("TOKEN")

CHANNEL_ID = 1576573838068809838
MESSAGE_ID = 1577080510839132231
PLACE_ID = 124237183976108 
UNIVERSE_ID = 10779644812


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


def get_game_data():
    try:
        game = requests.get(
            f"https://games.roblox.com/v1/games?universeIds={10779644812}",
            timeout=10
        ).json()["data"][0]

        return game

    except Exception as e:
        print(e)
        return None


@tasks.loop(minutes=5)
async def update_stats():
    channel = client.get_channel(1576573838068809838)

    if not channel:
        return

    try:
        message = await channel.fetch_message(1577080510839132231)

        data = get_game_data()

        if data is None:
            embed = discord.Embed(
                title="🎮 Momentum Roleplay",
                description="Roblox API niet bereikbaar.",
                color=discord.Color.red()
            )

        else:
            if data["playing"] > 0:
                status = "🟢 Actief"
                color = discord.Color.green()
            else:
                status = "🟡 Geen spelers online"
                color = discord.Color.orange()

            embed = discord.Embed(
                title="🎮 Momentum Roleplay",
                color=color
            )

            embed.add_field(name="📡 Status", value=status, inline=False)
            embed.add_field(name="👥 Spelers", value=data["playing"], inline=True)
            embed.add_field(name="👀 Bezoeken", value=f"{data['visits']:,}", inline=True)
            embed.add_field(name="⭐ Favorieten", value=f"{data['favoritedCount']:,}", inline=True)
            embed.set_footer(text="Momentum Roleplay • Automatisch bijgewerkt")

        await message.edit(embed=embed)

    except Exception as e:
        print(e)


@client.event
async def on_ready():
    print(f"Ingelogd als {client.user}")
    if not update_stats.is_running():
        update_stats.start()


client.run(TOKEN)