import discord
from discord.ext import commands
from discord import app_commands

class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="help", description="Alle Commands anzeigen.")
    async def help_cmd(self, i: discord.Interaction):
        e = discord.Embed(title="📖 RLD Main Bot – Commands", color=discord.Color.red())

        e.add_field(name="🛡️ Moderation",
            value="`/ban` `/unban` `/kick` `/timeout` `/untimeout` `/warn` `/warns` `/unwarn` `/clearwarns` `/clear` `/slowmode` `/lock` `/unlock` `/nick` `/purge-user` `/raid-mode` `/say` `/announce`",
            inline=False)

        e.add_field(name="ℹ️ Info",
            value="`/userinfo` `/serverinfo` `/avatar` `/ping` `/timestamp` `/botinfo`",
            inline=False)

        e.add_field(name="🎮 Fun",
            value="`/8ball` `/coinflip` `/wuerfel` `/rps` `/quote` `/poll` `/calc` `/meme`",
            inline=False)

        e.add_field(name="💤 AFK / ⏰ Reminder / 🎂 Geburtstag",
            value="`/afk set` `/afk list` `/remindme` `/geburtstag set` `/geburtstag liste`",
            inline=False)

        e.add_field(name="💰 Economy",
            value="`/eco balance` `/eco deposit` `/eco withdraw` `/eco daily` `/eco work` `/eco fish` `/eco mine` `/eco gamble` `/eco rob` `/eco pay` `/eco slots` `/eco rep` `/eco shop` `/eco buy` `/eco inventory` `/eco leaderboard` `/eco give` `/eco shop-add` `/eco shop-remove`",
            inline=False)

        e.add_field(name="🎉 Giveaway",
            value="`/giveaway start` `/giveaway end` `/giveaway reroll` `/giveaway list`",
            inline=False)

        e.add_field(name="💡 Vorschläge",
            value="`/suggest`",
            inline=False)

        e.add_field(name="🎫 Ticket",
            value="`/ticket setup` `/ticket team` `/ticket list` `/ticket add` `/ticket remove`",
            inline=False)

        e.add_field(name="✅ Verify",
            value="`/verify-setup` `/verify-role`",
            inline=False)

        e.add_field(name="👥 Team & Bewerbungen",
            value="`/team add` `/team remove` `/team liste` `/team abmelden` `/team notiz` `/team warn` `/team kick` `/bewerben`",
            inline=False)

        e.add_field(name="🚗 RL Teams",
            value="`/rlteam erstellen` `/rlteam einladen` `/rlteam join` `/rlteam leave` `/rlteam disband` `/rlteam liste` `/rlteam info` `/rlteam epic` `/rlteam result`",
            inline=False)

        e.add_field(name="📰 RSS",
            value="`/rss add` `/rss remove` `/rss list` `/rss toggle`",
            inline=False)

        e.add_field(name="🔔 Notifications",
            value="`/notif twitch` `/notif remove` `/notif list`",
            inline=False)

        e.add_field(name="⚙️ Custom Commands",
            value="`/cmd add` `/cmd remove` `/cmd list`",
            inline=False)

        e.add_field(name="🔧 Setup",
            value="`/setup automod` `/setup bot-status` `/setup member-role` `/setup badword-add` `/setup badword-remove` `/setup stat-channel` `/ticket team` `/verify-role`",
            inline=False)

        e.add_field(name="🔢 Counting",
            value="`/counting setup` `/counting reset` `/counting score`",
            inline=False)

        e.set_footer(text="Made by Rezyel | RLD Dashboard verfügbar")
        await i.response.send_message(embed=e)

async def setup(bot):
    await bot.add_cog(Help(bot))