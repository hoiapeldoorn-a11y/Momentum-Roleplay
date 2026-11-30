import discord
from discord.ext import tasks
import requests
import os

TOKEN = os.getenv("TOKEN")

CHANNEL_ID = 1576573838068809838
MESSAGE_ID = 1577066920752975883
PLACE_ID = 124237183976108 

client = discord.Client(intents=discord.Intents.default())


def get_game_data():
    try:
        universe = requests.get(
            f"https://apis.roblox.com/universes/v1/places/{124237183976108 }/universe"
        ).json()

        universe_id = universe["universeId"]

        game = requests.get(
            f"https://games.roblox.com/v1/games?universeIds={10779644812 }"
        ).json()["data"][0]

        return game

    except:
        return None


@tasks.loop(minutes=5)
async def update_stats():
    channel = client.get_channel(1576573838068809838)

    if not channel:
        return

    try:
        message = await channel.fetch_message(1577066920752975883)

        data = get_game_data()

        if data is None:
            status = "🔴 Offline"
            color = discord.Color.red()

            embed = discord.Embed(
                title="🎮 Momentum Roleplay",
                description="Roblox API niet bereikbaar.",
                color=color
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

            embed.add_field(
                name="📡 Status",
                value=status,
                inline=False
            )

            embed.add_field(
                name="👥 Spelers",
                value=data["playing"],
                inline=True
            )

            embed.add_field(
                name="👀 Bezoeken",
                value=f"{data['visits']:,}",
                inline=True
            )

            embed.add_field(
                name="⭐ Favorieten",
                value=f"{data['favoritedCount']:,}",
                inline=True
            )

            embed.set_footer(
                text="Momentum Roleplay • Automatisch bijgewerkt"
            )

        await message.edit(embed=embed)

    except Exception as e:
        print(e)


@client.event
async def on_ready():
    print(f"Ingelogd als {client.user}")
    update_stats.start()


client.run(TOKEN)