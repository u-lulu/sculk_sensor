import discord
import json
import asyncio
from datetime import datetime, date
from time import time

logging_channel_id = 1145165620082638928
logging_channel = None
support_server_id = 1101249440230154300
support_server_obj = None

def log(msg,alert=False):
	msg = str(msg).strip()
	print(date.today(), datetime.now().strftime("| %H:%M:%S |"), msg)
	try:
		if logging_channel is not None and not bot.is_closed():
			full_msg = f"<t:{int(time())}:R> `{msg}`"
			if alert:
				full_msg += f" (<@{ownerid}>)"
			asyncio.create_task(logging_channel.send(full_msg))
	except Exception as e:
		print(date.today(), datetime.now().strftime("| %H:%M:%S |"), f"Could not log previous message: {e}")

# magic spell that gets the bot running
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

intents = discord.Intents.default()
intents.message_content = True

bot = discord.Bot(status=discord.Status.dnd,intents=intents)

log("Loading token")
token_file = open('token.json')
token_file_data = json.load(token_file)
ownerid = token_file_data["owner_id"]
token = token_file_data["token"]
token_file.close()
del token_file_data

log("Loading settings")
settings_file = open('settings.json')
settings_file_data = json.load(settings_file)
bridge_channel = settings_file_data["bridge_channel"]
bridge_user = settings_file_data["bridge_user"]
settings_file.close()
del settings_file_data

user_index = {}
minecraft_timestamps = {}

@bot.event
async def on_ready():
	try:
		log("Checking for support server...")
		global support_server_obj
		support_server_obj = await bot.fetch_guild(support_server_id)
		log(f"Support server found: {support_server_obj.name} ({support_server_obj.id})")
	except Exception as e:
		log(f"Support server could not be found: {e}")
		support_server_obj = None

	try:
		log("Checking for logging channel...")
		global logging_channel
		logging_channel = await bot.fetch_channel(logging_channel_id)
		log(f"Hello logging channel!: {logging_channel.name} ({logging_channel.id})")
	except Exception as e:
		log(f"Logging channel could not be found: {e}")
		logging_channel = None
	
	await bot.change_presence(status=discord.Status.online)
	log(f"{bot.user} is ready and online in {len(bot.guilds)} guilds!")

@bot.event
async def on_message(message: discord.Message):
	if message.author.id == bridge_user and message.channel.id == bridge_channel:
		words = message.content.split(" ")
		
		# last word being "joined" means its a join message
		# colon being present means its a sent message
		if words[-1] == "joined" or words[0][-1] == ":":
			# strip colon from username if there is one
			# only handle usernames as a lowercase
			username = words[0].replace(":","").lower()

			if username == "server":
				# system messages get skipped
				return

			minecraft_timestamps[username] = time()
			print(minecraft_timestamps)

@bot.command(description="Shuts down the bot. Will not work unless you own the bot.")
async def shutdown(ctx):
	if ctx.author.id == ownerid:
		log(f"Shutdown request accepted ({ctx.author.id})")
		await ctx.defer()
		await bot.change_presence(status=discord.Status.dnd)
		await ctx.respond(f"Restarting.")
		await bot.close()
	else:
		log(f"Shutdown request denied ({ctx.author.id})")
		await ctx.respond(f"Only <@{ownerid}> may use this command.",ephemeral=True)

@bot.command(description="Associates a minecraft username with a Discord user.")
async def associate(ctx,
                    discord_user: discord.Option(discord.Member,"The Discord user to associate",required=True),
					minecraft_username: discord.Option(str,"The Minecraft username to associate",min_length=3,max_length=16,required=True)):
	minecraft_username = minecraft_username.lower()
	member_id = discord_user.id
	user_index[minecraft_username] = member_id
	print(user_index)
	await ctx.respond(f"Associated **{discord_user.name}** ({discord_user.id}) with Minecraft username `{minecraft_username}`.")

async def minecraft_username_autocomp(ctx):
	return list(user_index.keys())

@bot.command(description="Remove an associated Minecraft username from the list.")
async def disassociate(ctx,
                    minecraft_username: discord.Option(str,"The Minecraft username to associate",min_length=3,max_length=16,required=True,autocomplete=discord.utils.basic_autocomplete(minecraft_username_autocomp))):
	minecraft_username = minecraft_username.lower()
	del user_index[minecraft_username]
	print(user_index)
	await ctx.respond(f"Disassociated `{minecraft_username}` from any associated Discord user.")

@bot.command(description="Display a list of all associated users and their last activity.")
async def activity_list(ctx):
	pass

log("Starting bot session")
bot.run(token)