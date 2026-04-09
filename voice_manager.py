import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import asyncio

class VoiceManager(commands.Cog):
    def __init__ (self, bot):
        self.bot = bot
        self.voice_channels = {}
        self.load_voice_channels()

