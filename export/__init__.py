from .cog import Export


async def setup(bot):
    await bot.add_cog(Export(bot))
