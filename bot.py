import os

import discord
from dotenv import load_dotenv

load_dotenv()

intents = discord.Intents.default()
intents.voice_states = True

bot = discord.Client(intents=intents)
tree = discord.app_commands.CommandTree(bot)


@bot.event
async def on_ready():
    await tree.sync()
    print(f"Bot conectado como {bot.user}")


@tree.command(name="join", description="Conecta el bot a tu canal de voz")
async def join(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True, ephemeral=True)

    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.followup.send("Debes estar en un canal de voz.", ephemeral=True)
        return

    channel = interaction.user.voice.channel

    try:
        if interaction.guild.voice_client:
            await interaction.guild.voice_client.move_to(channel)
        else:
            await channel.connect(timeout=20.0, reconnect=True)

        await interaction.followup.send(f"Conectado a {channel.name}.", ephemeral=True)
    except Exception as exc:
        await interaction.followup.send(f"Falló la conexión al canal de voz: {exc}", ephemeral=True)
        raise


@tree.command(name="leave", description="Desconecta el bot del canal de voz")
async def leave(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True, ephemeral=True)

    if not interaction.guild.voice_client:
        await interaction.followup.send("No estoy conectado a un canal de voz.", ephemeral=True)
        return

    await interaction.guild.voice_client.disconnect()
    await interaction.followup.send("Desconectado.", ephemeral=True)


def main() -> None:
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise RuntimeError("Falta DISCORD_BOT_TOKEN en el entorno.")
    bot.run(token)


if __name__ == "__main__":
    main()
