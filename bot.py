import os

import discord
import httpx
from dotenv import load_dotenv

load_dotenv()

intents = discord.Intents.default()
intents.voice_states = True

client = discord.Client(intents=intents)
tree = discord.app_commands.CommandTree(client)
backend_host = os.getenv("BACKEND_HOST", "127.0.0.1")
backend_port = os.getenv("BACKEND_PORT", "8000")
backend_base_url = f"http://{backend_host}:{backend_port}"


async def ensure_connected_to(channel: discord.VoiceChannel) -> None:
    voice_client = channel.guild.voice_client
    if voice_client:
        if voice_client.channel.id != channel.id:
            await voice_client.move_to(channel)
    else:
        await channel.connect(timeout=20.0, reconnect=True)


async def maybe_disconnect_when_alone(guild: discord.Guild) -> None:
    voice_client = guild.voice_client
    if not voice_client or not voice_client.channel:
        return

    non_bot_members = [member for member in voice_client.channel.members if not member.bot]
    if not non_bot_members:
        await voice_client.disconnect()


@client.event
async def on_ready():
    await tree.sync()
    print(f"Bot conectado como {client.user}")


@tree.command(name="join", description="Conecta el bot a tu canal de voz")
async def join(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.followup.send("Debes estar en un canal de voz.", ephemeral=True)
        return

    channel = interaction.user.voice.channel

    try:
        await ensure_connected_to(channel)
        await interaction.followup.send(f"Conectado a {channel.name}.", ephemeral=True)
    except Exception as exc:
        await interaction.followup.send(f"Error al conectar: {exc}", ephemeral=True)
        raise


@tree.command(name="leave", description="Desconecta el bot del canal de voz")
async def leave(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    if not interaction.guild.voice_client:
        await interaction.followup.send("No estoy conectado a un canal de voz.", ephemeral=True)
        return

    await interaction.guild.voice_client.disconnect()
    await interaction.followup.send("Desconectado.", ephemeral=True)


@tree.command(name="ask", description="Envía una pregunta al backend local")
@discord.app_commands.describe(pregunta="Pregunta que quieres enviar")
async def ask(interaction: discord.Interaction, pregunta: str):
    await interaction.response.defer(ephemeral=True)

    payload = {
        "guild_id": str(interaction.guild_id or ""),
        "channel_id": str(interaction.channel_id),
        "user_id": str(interaction.user.id),
        "user_name": interaction.user.display_name,
        "question": pregunta,
    }

    try:
        async with httpx.AsyncClient(timeout=180.0) as http_client:
            response = await http_client.post(f"{backend_base_url}/ask", json=payload)
            response.raise_for_status()
            data = response.json()

        answer = data.get("answer", "El backend respondió sin texto.")
        await interaction.followup.send(answer, ephemeral=True)
    except Exception as exc:
        await interaction.followup.send(f"Error al consultar el backend: {exc}", ephemeral=True)
        raise


def main() -> None:
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise RuntimeError("Falta DISCORD_BOT_TOKEN en el entorno.")
    client.run(token)


if __name__ == "__main__":
    main()
