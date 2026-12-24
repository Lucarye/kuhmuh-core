from .cog import NachrichtenInfo


async def setup(bot):
    await bot.add_cog(NachrichtenInfo(bot))
