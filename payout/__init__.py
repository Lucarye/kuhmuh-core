from .payout_cog import PayoutCog


async def setup(bot):
    await bot.add_cog(PayoutCog(bot))
